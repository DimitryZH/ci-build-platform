"""Offline accounting and producer fail-closed regressions; no Docker daemon."""
from contextlib import contextmanager
import json
from pathlib import Path
import tempfile
import traceback
import unittest
from unittest.mock import patch

from ci import memory_budget as budget, online_shop as producer


class MemoryBudgetTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.output = Path(temporary.name)
        self.commands = []
        self.events = 0
        self.limit = budget.LIMIT
        self.swap = budget.LIMIT
        self.oom = 0

    def execute(self, command, cwd=None):
        self.commands.append(command)
        if command[1] == 'inspect':
            return json.dumps([dict(HostConfig=dict(Memory=self.limit, MemorySwap=self.swap),
                                    State=dict(Running=True))]).encode()
        if command[1] == 'exec':
            if command[3] == 'sh':
                return str(self.limit).encode()
            file = command[-1].split('/')[-1]
            if file == 'memory.events':
                self.events += 1
                return f'max 100\noom {self.oom if self.events > 1 else 0}\noom_kill 0\n'.encode()
            return {'memory.max': str(self.limit).encode(), 'memory.swap.max': b'0',
                    'memory.peak': str(self.limit).encode()}[file]
        return b''

    def assessment(self):
        return dict(totalBytes=4096*budget.MIB, availableBytes=3500*budget.MIB,
                    requiredAvailableBytes=budget.AVAILABLE, status='passed', reason='sufficient-memory')

    def scope(self, component='cartservice'):
        return budget.scope(dict(id=component), self.output, self.execute)

    def record(self):
        return json.loads((self.output / 'cartservice.memory-budget.json').read_bytes())

    def test_preflight_boundary_and_invalid_accounting(self):
        path = self.output / 'meminfo'
        for available, status in ((3407872, 'passed'), (3407871, 'failed')):
            path.write_text(f'MemTotal: 4000000 kB\nMemAvailable: {available} kB\n')
            result = budget.preflight(path)
            self.assertEqual(result['availableBytes'], available*1024)
            self.assertEqual(result['status'], status)
        for raw in ('', 'MemAvailable: 4000000 kB', 'MemTotal: x kB',
                    'MemTotal: 4000000 kB\nMemAvailable: 4000001 kB',
                    'MemTotal: 4000000 kB\nMemAvailable: 3500000 MB',
                    'MemTotal: 4000000 kB\nMemTotal: 4000000 kB\nMemAvailable: 3500000 kB'):
            path.write_text(raw)
            with self.subTest(raw=raw):
                self.assertEqual(budget.preflight(path)['status'], 'failed')

    def test_preflight_failure_never_creates_builder(self):
        failed = self.assessment() | dict(availableBytes=3000*budget.MIB,
                                         status='failed', reason='insufficient-memory')
        with patch.object(budget, 'preflight', return_value=failed):
            with self.assertRaises(ValueError), self.scope():
                self.fail('must not build')
        self.assertEqual(self.commands, [])
        self.assertEqual(self.record()['cleanup'], 'not-created')

    def test_insufficient_memory_retains_actual_values_and_required_threshold(self):
        text = 'MemTotal: 4000000 kB\nMemAvailable: 3000000 kB\n'
        with patch.object(budget.Path, 'read_text', return_value=text):
            with self.assertRaisesRegex(ValueError, 'insufficient-memory'), self.scope():
                self.fail('must not build')
        record = self.record()
        self.assertEqual(record['memoryBudgetVersion'], 2)
        self.assertEqual(record['hostBefore'], dict(totalBytes=4000000*1024, availableBytes=3000000*1024))
        self.assertEqual(record['preflight'], dict(requiredAvailableBytes=3328*1024*1024,
                                                 status='failed', reason='insufficient-memory'))
        self.assertEqual(record['cleanup'], 'not-created')
        self.assertEqual(self.commands, [])

    def test_boundary_pass_retains_actual_values_and_unchanged_enforcement(self):
        with patch.object(budget.Path, 'read_text', return_value='MemTotal: 4000000 kB\nMemAvailable: 3407872 kB'):
            with self.scope():
                pass
        record = self.record()
        self.assertEqual(record['preflight'], dict(requiredAvailableBytes=3489660928,
                                                 status='passed', reason='sufficient-memory'))
        self.assertEqual(record['hostBefore']['availableBytes'], 3489660928)
        self.assertEqual(record['buildkitLimitBytes'], 3221225472)
        self.assertEqual(record['swapLimitBytes'], 0)
        self.assertEqual(record['status'], 'passed')

    def test_missing_accounting_retains_valid_partial_values(self):
        for text, total, available in (('', None, None), ('MemTotal: 4000000 kB', 4096000000, None),
                                       ('MemAvailable: 3000000 kB', None, 3072000000)):
            with self.subTest(text=text), patch.object(budget.Path, 'read_text', return_value=text):
                with self.assertRaisesRegex(ValueError, 'missing-accounting'), self.scope():
                    self.fail('must not build')
            record = self.record()
            self.assertEqual(record['hostBefore'], dict(totalBytes=total, availableBytes=available))
            self.assertEqual(record['preflight']['reason'], 'missing-accounting')
            self.assertEqual(self.commands, [])

    def test_malformed_accounting_is_safe_and_does_not_guess_invalid_fields(self):
        secret = 'private-credential-marker'
        for bad in ('-1 kB', '3500000 MB', secret + ' kB', '9'*5000 + ' kB',
                    '3000000 kB\nMemAvailable: 3000000 kB'):
            text = 'MemTotal: 4000000 kB\nMemAvailable: ' + bad + '\nAuthorization: Bearer ' + secret
            with self.subTest(bad=bad[:20]), patch.object(budget.Path, 'read_text', return_value=text):
                with self.assertRaisesRegex(ValueError, 'malformed-accounting'), self.scope():
                    self.fail('must not build')
            record = self.record()
            self.assertEqual(record['hostBefore'], dict(totalBytes=4096000000, availableBytes=None))
            self.assertNotIn(secret, json.dumps(record))
            self.assertNotIn('Authorization', json.dumps(record))
            self.assertEqual(self.commands, [])
        with patch.object(budget.Path, 'read_text', return_value='MemTotal: 1 kB\nMemAvailable: 2 kB'):
            with self.assertRaisesRegex(ValueError, 'malformed-accounting'), self.scope():
                pass
        self.assertEqual(self.record()['hostBefore'], dict(totalBytes=1024, availableBytes=2048))

    def test_read_failure_and_bad_encoding_retain_only_allowlisted_evidence(self):
        secret = 'credential https://user:private-token@private.invalid/path/ref\n::error::\x1b[31m'
        for error, reason in ((PermissionError(secret), 'read-error'),
                              (FileNotFoundError(secret), 'read-error'),
                              (OSError(secret), 'read-error'),
                              (UnicodeDecodeError('ascii', b'\xff', 0, 1, secret), 'malformed-accounting')):
            with self.subTest(error=type(error).__name__), patch.object(budget.Path, 'read_text', side_effect=error):
                try:
                    with self.scope():
                        self.fail('must not build')
                except ValueError as caught:
                    rendered = ''.join(traceback.format_exception(caught))
                    producer.record_failure(self.output, caught)
                else:
                    self.fail('read failure accepted')
            record = self.record()
            self.assertEqual(set(record), {'memoryBudgetVersion', 'componentId', 'buildkitLimitBytes',
                'guestAllowanceMiB', 'emergencyReserveMiB', 'status', 'hostBefore', 'preflight', 'cleanup'})
            self.assertEqual(record['hostBefore'], dict(totalBytes=None, availableBytes=None))
            self.assertEqual(record['preflight'], dict(requiredAvailableBytes=3489660928, status='failed', reason=reason))
            serialized = json.dumps(record) + (self.output / 'failure.json').read_text() + rendered
            for forbidden in ('private-token', 'private.invalid', '::error::', '\x1b', 'PermissionError', 'UnicodeDecodeError'):
                self.assertNotIn(forbidden, serialized)
            self.assertEqual(record['cleanup'], 'not-created')
            self.assertEqual(self.commands, [])

    def test_measurements_are_persisted_before_failure_guard(self):
        require = budget.require
        def observe(condition, message):
            self.assertFalse(condition)
            record = self.record()
            self.assertEqual(record['hostBefore']['availableBytes'], 1024)
            self.assertEqual(record['preflight']['reason'], 'insufficient-memory')
            require(condition, message)
        with patch.object(budget.Path, 'read_text', return_value='MemTotal: 4000000 kB\nMemAvailable: 1 kB'), \
                patch.object(budget, 'require', side_effect=observe):
            with self.assertRaises(ValueError), self.scope():
                self.fail('must not build')
        self.assertEqual(self.commands, [])

    def test_real_preflight_failures_block_all_producer_docker_operations(self):
        work = self.output / 'work'
        work.mkdir()
        (work / 'build.contract.json').write_bytes(b'{}')
        plan = dict(workloadPath='work', sourceRevision='a'*40, components=[dict(id='cartservice')])
        data = dict(plan=plan, planSha256=producer.sha(producer.encoded(plan)),
                    destinations=dict(cartservice='example/cart'), contractSha256=producer.sha(b'{}'),
                    request=dict(runId=1, attempt=1), selection={})
        class Registry:
            def __init__(self, repository):
                pass
            def manifest(self, tag):
                return None
        for text in ('MemTotal: 4000000 kB\nMemAvailable: 1 kB', '',
                     'MemTotal: bad kB\nMemAvailable: 1 kB', PermissionError('private-read-error')):
            read = dict(side_effect=text) if isinstance(text, Exception) else dict(return_value=text)
            with self.subTest(text=type(text).__name__), patch.object(budget.Path, 'read_text', **read):
                with self.assertRaises(ValueError):
                    producer.publish(self.output, data, data['request'], self.output, self.execute, Registry,
                                     lambda *_: (plan, data['destinations']), build_scope=lambda c: self.scope(c['id']))
            self.assertEqual(self.commands, [])  # No builder/build/load/push or cleanup retry.
            self.assertEqual(self.record()['cleanup'], 'not-created')
            self.assertTrue((self.output / 'cartservice.failure.json').exists())

    def test_evidence_write_failure_blocks_builder(self):
        with patch.object(budget, 'preflight', return_value=self.assessment()), \
                patch.object(budget, 'write', side_effect=PermissionError('private-write-error')):
            with self.assertRaises(PermissionError), self.scope():
                self.fail('must not build')
        self.assertEqual(self.commands, [])

    def test_exact_limits_pressure_evidence_and_cleanup(self):
        with patch.object(budget, 'preflight', return_value=self.assessment()):
            with self.scope() as name:
                self.assertTrue(name.startswith('cart-budget-'))
        self.assertIn('memory=3072m,memory-swap=3072m', self.commands[0])
        self.assertEqual(self.commands[-1][1:4], ['buildx', 'rm', '--force'])
        record = self.record()
        self.assertEqual(record['status'], 'passed')
        self.assertEqual(record['eventsAfter']['max'], 100)
        self.assertEqual(record['peakBytes'], budget.LIMIT)

    def test_unverified_limits_block_build_and_cleanup(self):
        for field in ('limit', 'swap'):
            setattr(self, field, 0)
            with patch.object(budget, 'preflight', return_value=self.assessment()):
                with self.assertRaises(ValueError), self.scope():
                    self.fail('must not build')
            self.assertEqual(self.record()['cleanup'], 'removed')
            setattr(self, field, budget.LIMIT)

    def test_build_failure_retains_pressure_and_removes_builder(self):
        with patch.object(budget, 'preflight', return_value=self.assessment()):
            with self.assertRaisesRegex(RuntimeError, 'build failed'), self.scope():
                raise RuntimeError('build failed')
        self.assertEqual(self.record()['status'], 'failed')
        self.assertIn('eventsAfter', self.record())
        self.assertEqual(self.record()['cleanup'], 'removed')

    def test_oom_blocks_success(self):
        self.oom = 1
        with patch.object(budget, 'preflight', return_value=self.assessment()):
            with self.assertRaisesRegex(ValueError, 'OOM'), self.scope():
                pass
        self.assertEqual(self.record()['status'], 'failed')

    def test_other_components_have_no_budget_side_effects(self):
        for component in ('frontend', 'adservice'):
            with self.scope(component) as name:
                self.assertIsNone(name)
        self.assertEqual(self.commands, [])
        self.assertFalse(list(self.output.iterdir()))

    def test_missing_or_malformed_cgroup_fails_closed(self):
        for raw in (b'', b'max x', b'max 0\noom 0\noom 0\noom_kill 0', b'raw error'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                budget.counters(raw)

    def test_bootstrap_failure_still_removes_builder(self):
        def execute(command, cwd=None):
            if command[1:3] == ['buildx', 'inspect']:
                raise RuntimeError('bootstrap failed')
            return self.execute(command, cwd)
        with patch.object(budget, 'preflight', return_value=self.assessment()):
            with self.assertRaises(RuntimeError), budget.scope(dict(id='cartservice'), self.output, execute):
                self.fail('must not build')
        self.assertEqual(self.record()['cleanup'], 'removed')

    def test_cleanup_failure_is_not_success(self):
        def execute(command, cwd=None):
            if command[1:3] == ['buildx', 'rm']:
                raise RuntimeError('cleanup failed')
            return self.execute(command, cwd)
        with patch.object(budget, 'preflight', return_value=self.assessment()):
            with self.assertRaises(RuntimeError), budget.scope(dict(id='cartservice'), self.output, execute):
                pass
        self.assertEqual(self.record()['cleanup'], 'failed')
        self.assertEqual(self.record()['status'], 'failed')

    def test_cgroup_swap_mismatch_blocks_build(self):
        def execute(command, cwd=None):
            if command[-1] == '/sys/fs/cgroup/memory.swap.max':
                return b'1024'
            return self.execute(command, cwd)
        with patch.object(budget, 'preflight', return_value=self.assessment()):
            with self.assertRaises(ValueError), budget.scope(dict(id='cartservice'), self.output, execute):
                self.fail('must not build')
        self.assertEqual(self.record()['cleanup'], 'removed')

    def test_older_kernel_peak_unavailable_is_explicit(self):
        def execute(command, cwd=None):
            if command[1] == 'exec' and command[3] == 'sh':
                return b'unavailable'
            return self.execute(command, cwd)
        with patch.object(budget, 'preflight', return_value=self.assessment()):
            with budget.scope(dict(id='cartservice'), self.output, execute):
                pass
        self.assertIsNone(self.record()['peakBytes'])
        self.assertTrue(self.record()['limitsVerified'])
        self.assertEqual(self.record()['status'], 'passed')

    def test_producer_guard_failure_prevents_build_load_and_push(self):
        work = self.output / 'work'
        work.mkdir()
        contract = b'{}'
        (work / 'build.contract.json').write_bytes(contract)
        plan = dict(workloadPath='work', sourceRevision='a' * 40,
                    components=[dict(id='cartservice')])
        data = dict(plan=plan, planSha256=producer.sha(producer.encoded(plan)),
                    destinations=dict(cartservice='example/cart'), contractSha256=producer.sha(contract),
                    request=dict(runId=1, attempt=1), selection={})
        @contextmanager
        def reject(component):
            raise ValueError('memory budget rejected')
            yield
        class Registry:
            def __init__(self, repository):
                pass
            def manifest(self, tag):
                return None
        with self.assertRaisesRegex(ValueError, 'memory budget rejected'):
            producer.publish(self.output, data, data['request'], self.output, self.execute, Registry,
                             lambda *_: (plan, data['destinations']), build_scope=reject)
        self.assertEqual(self.commands, [])
        self.assertTrue((self.output / 'cartservice.failure.json').exists())

    def test_producer_explicitly_selects_bounded_builder_and_cleans_on_failure(self):
        work = self.output / 'work'
        work.mkdir()
        (work / 'build.contract.json').write_bytes(b'{}')
        component = dict(id='cartservice', dockerfile='Dockerfile', buildContext='src',
                         target=None, buildArguments={})
        plan = dict(workloadPath='work', sourceRevision='a' * 40, platform='linux/amd64',
                    components=[component])
        data = dict(plan=plan, planSha256=producer.sha(producer.encoded(plan)),
                    destinations=dict(cartservice='example/cart'), contractSha256=producer.sha(b'{}'),
                    request=dict(runId=1, attempt=1), selection={})
        class Registry:
            def __init__(self, repository):
                pass
            def manifest(self, tag):
                return None
        def execute(command, cwd=None):
            if command[1:3] == ['buildx', 'build']:
                self.commands.append(command)
                raise RuntimeError('simulated build failure')
            return self.execute(command, cwd)
        with patch.object(budget, 'preflight', return_value=self.assessment()):
            with self.assertRaisesRegex(RuntimeError, 'simulated build failure'):
                producer.publish(self.output, data, data['request'], self.output, execute, Registry,
                                 lambda *_: (plan, data['destinations']),
                                 build_scope=lambda c: budget.scope(c, self.output, execute))
        command = next(c for c in self.commands if c[1:3] == ['buildx', 'build'])
        self.assertEqual(command[3], '--builder')
        self.assertEqual(command[4], self.commands[0][self.commands[0].index('--name') + 1])
        self.assertEqual(self.record()['status'], 'failed')
        self.assertEqual(self.record()['cleanup'], 'removed')
        self.assertFalse(any(c[1] in ('push', 'load', 'pull') for c in self.commands))


if __name__ == '__main__':
    unittest.main()
