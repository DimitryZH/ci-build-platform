"""Measurement-only dispatch binding and stop barrier; offline only."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml
from ci import trail_supply as trail, memory_budget as budget, online_shop as producer
from test_trail_supply import environment
from test_owner_execution import controller, config, responses

ROOT = Path(__file__).resolve().parents[1]
ACCEPTED = ROOT / 'docs/evidence/issue-3/50694286565-1'


class MeasurementTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.event = self.root / 'event.json'
        self.inputs = dict(profile=trail.COMPONENT_PROFILE['profile'], components='cartservice',
                           reviewed=True, mode='measurement-only')
        self.env = environment() | {'GITHUB_EVENT_PATH': str(self.event)}
        self.reference = producer.identity(self.env)
        self.full = json.loads((ACCEPTED / 'full-plan.json').read_bytes())
        self.release = (ACCEPTED / 'source-release.json').read_bytes()
        self.serial = 0

    def invoke(self, operation, inputs=None, handoff=None, text=None, error=None, real_source=None):
        self.serial += 1
        output = self.root / ('output-' + str(self.serial))
        producer.write(self.event, {'inputs': self.inputs if inputs is None else inputs})
        source = real_source or self.root / 'source'
        argv = ['trail', operation, '--source', str(source), '--output', str(output)]
        if handoff:
            argv += ['--handoff', str(handoff)]
        with ExitStack() as stack:
            stack.enter_context(patch.object(sys, 'argv', argv))
            stack.enter_context(patch.object(trail.os, 'environ', self.env))
            stack.enter_context(patch.object(producer, 'materialize'))
            if real_source is None:
                selected_inputs = self.inputs if inputs is None else inputs
                ids = selected_inputs.get('components', 'frontend').split() or ['frontend']
                selected = self.full | {'components': [c for c in self.full['components'] if c['id'] in ids]}
                stack.enter_context(patch.object(trail, 'plans', return_value=(self.full, selected)))
                stack.enter_context(patch.object(trail, 'source_metadata', return_value=json.loads(self.release)))
                stack.enter_context(patch.object(trail, 'release_bytes', return_value=self.release))
            else:
                metadata = trail.source_metadata
                stack.enter_context(patch.object(trail, 'source_metadata', side_effect=lambda r, fetch=True: metadata(r, fetch=False)))
            if text is not None or error is not None:
                stack.enter_context(patch.object(budget.Path, 'read_text', **(
                    dict(side_effect=error) if error else dict(return_value=text))))
            trail.main()
        return output

    def request(self, inputs=None, real_source=None):
        return self.invoke('request', inputs, real_source=real_source) / 'request.json'

    def measurement(self, text):
        handoff = self.request()
        with patch.object(producer, 'publish') as publish, patch.object(budget, 'scope') as scope, \
                patch.object(producer, 'logged_executor') as executor, patch.object(producer, 'Registry') as registry:
            output = self.invoke('measure', handoff=handoff, text=text)
        for forbidden in (publish, scope, executor, registry):
            forbidden.assert_not_called()
        self.assertEqual({p.name for p in output.iterdir()},
                         {'request.json', 'plan.json', 'full-plan.json', 'source-release.json',
                          'cartservice.memory-measurement.json'})
        return json.loads((output / 'cartservice.memory-measurement.json').read_bytes())

    def test_mode_is_owner_main_attempt_one_and_cartservice_only(self):
        trail.policy(self.env, self.inputs)
        for change in ({'mode': ''}, {'mode': None}, {'mode': 'other'}, {'reviewed': False},
                       {'components': 'adservice'}, {'components': 'cartservice frontend'},
                       {'components': 'cartservice cartservice'}, {'extra': True},
                       {'profile': trail.PROFILE['profile'], 'components': ''}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                trail.policy(self.env, self.inputs | change)
        for key, value in [('GITHUB_ACTOR', 'external'), ('GITHUB_TRIGGERING_ACTOR', 'external'),
                           ('GITHUB_REF', 'refs/heads/other'), ('GITHUB_RUN_ATTEMPT', '2'),
                           ('GITHUB_EVENT_NAME', 'workflow_run'), ('GITHUB_WORKFLOW_SHA', 'c'*40)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                trail.policy(self.env | {key: value}, self.inputs)

    def test_request_v4_and_existing_controller_payload_are_correlated(self):
        path = self.request()
        data = json.loads(path.read_bytes())
        self.assertEqual((data['requestVersion'], data['mode']), (4, 'measurement-only'))
        self.assertEqual(data['request'], self.reference)
        body = json.loads((path.parent / 'controller.json').read_bytes())
        self.assertEqual(body, trail.controller_request(self.reference, trail.COMPONENT_PROFILE))
        self.assertEqual(body['request_version'], 2)
        cloud = controller.Cloud(config() | {'APPROVED_TRAIL_WORKFLOW_SHA': 'b'*40})
        replies = responses()
        replies[4]['path'] = '.github/workflows/trail-supply.yml'
        with patch.object(cloud, 'call', side_effect=replies):
            cloud.validate_request(body)

    def test_artifact_cannot_remove_replace_or_inject_mode(self):
        path = self.request()
        original = json.loads(path.read_bytes())
        altered = [original | {'mode': 'acceptance'}, original | {'requestVersion': 3},
                   {k: v for k, v in original.items() if k != 'mode'},
                   original | {'request': original['request'] | {'attempt': 2}},
                   original | {'request': original['request'] | {'runId': 999}},
                   original | {'request': original['request'] | {'workflowRevision': 'c'*40}},
                   original | {'selection': trail.selection(['adservice'])}]
        for value in altered:
            producer.write(path, value)
            with self.subTest(value=value.get('mode')), patch.object(budget, 'measure') as measure, \
                    patch.object(producer, 'publish') as publish, self.assertRaises(ValueError):
                self.invoke('measure', handoff=path)
            measure.assert_not_called()
            publish.assert_not_called()

    def test_dispatch_mode_and_cli_operation_cannot_be_swapped(self):
        path = self.request()
        acceptance = self.inputs | {'mode': 'acceptance'}
        for operation, inputs in [('build', self.inputs), ('measure', acceptance), ('build', acceptance)]:
            with self.subTest(operation=operation, mode=inputs['mode']), \
                    patch.object(producer, 'publish') as publish, patch.object(budget, 'scope') as scope, \
                    self.assertRaises(ValueError):
                self.invoke(operation, inputs, handoff=path)
            publish.assert_not_called()
            scope.assert_not_called()
        path = self.request(acceptance)
        with patch.object(budget, 'measure') as measure, self.assertRaises(ValueError):
            self.invoke('measure', handoff=path)
        measure.assert_not_called()

    def test_pass_only_measures_and_never_reaches_publication(self):
        record = self.measurement('MemTotal: 4000000 kB\nMemAvailable: 3500000 kB')
        self.assertEqual((record['memoryBudgetVersion'], record['evidenceKind'], record['status']),
                         (2, 'measurement-only', 'passed'))
        self.assertEqual(record['preflight']['status'], 'passed')
        self.assertFalse(record['builderCreated'])
        self.assertNotIn('limitsVerified', record)
        self.assertEqual(record['measurement'], dict(mode='measurement-only', phase=budget.MEASUREMENT_PHASE,
                         runId=123, attempt=1, toolingRevision='b'*40, workflowRevision='b'*40,
                         buildxDriver='docker', acceptanceBuildxDriver='docker-container',
                         defaultBuildkitContainerStarted=False, registryLoginPerformed=False,
                         publicationPrecheckPerformed=False))

    def test_below_threshold_retains_values_without_admitting_a_build(self):
        record = self.measurement('MemTotal: 4000000 kB\nMemAvailable: 3000000 kB')
        self.assertEqual(record['status'], 'passed')  # Measurement succeeded, not admission.
        self.assertEqual(record['hostBefore'], dict(totalBytes=4096000000, availableBytes=3072000000))
        self.assertEqual(record['preflight'], dict(requiredAvailableBytes=3489660928,
                                                 status='failed', reason='insufficient-memory'))
        self.assertEqual(record['buildkitLimitBytes'], 3221225472)

    def test_missing_malformed_and_read_errors_are_safe_measurement_blockers(self):
        path = self.request()
        for text, error, reason in [('', None, 'missing-accounting'),
                                   ('MemTotal: private-secret kB', None, 'malformed-accounting'),
                                   (None, PermissionError('private-secret /private/path'), 'read-error')]:
            with patch.object(producer, 'publish') as publish, patch.object(budget, 'scope') as scope:
                with self.assertRaises(ValueError) as caught:
                    self.invoke('measure', handoff=path, text=text, error=error)
            publish.assert_not_called()
            scope.assert_not_called()
            output = self.root / ('output-' + str(self.serial))
            record = json.loads((output / 'cartservice.memory-measurement.json').read_bytes())
            self.assertEqual((record['status'], record['preflight']['reason']), ('failed', reason))
            self.assertNotIn('private-secret', json.dumps(record) + str(caught.exception))
            self.assertTrue((output / 'failure.json').exists())

    def test_acceptance_and_frontend_metadata_and_publication_route_remain(self):
        for payload, version in [(dict(profile=trail.PROFILE['profile'], reviewed=True), 2),
                                 (dict(profile=trail.COMPONENT_PROFILE['profile'], components='adservice', reviewed=True), 3)]:
            legacy = self.request(payload)
            explicit = self.request(payload | {'mode': 'acceptance'})
            data = json.loads(legacy.read_bytes())
            self.assertEqual(data, json.loads(explicit.read_bytes()))
            self.assertEqual(data['requestVersion'], version)
            self.assertNotIn('mode', data)
            with patch.object(producer, 'publish') as publish, patch.object(trail, 'publication_index'), \
                    patch.object(budget, 'measure') as measure:
                self.invoke('build', payload, handoff=legacy)
            publish.assert_called_once()
            measure.assert_not_called()

    def test_bad_plan_still_blocks_measurement(self):
        path = self.request()
        data = json.loads(path.read_bytes())
        data['planSha256'] = '0'*64
        producer.write(path, data)
        with patch.object(budget, 'measure') as measure, self.assertRaises(ValueError):
            self.invoke('measure', handoff=path)
        measure.assert_not_called()

    def test_workflow_stop_barrier_and_registry_credentials_unavailable(self):
        workflow = yaml.safe_load((ROOT / '.github/workflows/trail-supply.yml').read_text())
        measurement = workflow['jobs']['measure']
        self.assertEqual(measurement['if'], "inputs.mode == 'measurement-only'")
        self.assertEqual(workflow['jobs']['build']['if'], "inputs.mode == 'acceptance' || inputs.mode == ''")
        self.assertNotIn('secrets.', json.dumps(measurement))
        actions = [s.get('uses', '').split('@')[0] for s in measurement['steps']]
        self.assertNotIn('docker/login-action', actions)
        setup = next(s for s in measurement['steps'] if s.get('uses', '').startswith('docker/setup-buildx-action@'))
        self.assertEqual(setup['with']['driver'], 'docker')
        commands = '\n'.join(s.get('run', '') for s in measurement['steps'])
        self.assertIn('ci.trail_supply measure ', commands)
        for forbidden in ('ci.trail_supply build ', 'docker build', 'docker pull', 'docker push',
                          'docker load', 'producer.publish', 'memory_budget.scope'):
            self.assertNotIn(forbidden, commands)
        build = workflow['jobs']['build']
        self.assertTrue(any(s.get('uses', '').startswith('docker/login-action@') for s in build['steps']))

    def test_failure_upload_singleton_rerun_and_lifecycle_guards_remain(self):
        workflow = yaml.safe_load((ROOT / '.github/workflows/trail-supply.yml').read_text())
        measurement, build = workflow['jobs']['measure'], workflow['jobs']['build']
        self.assertEqual(workflow['concurrency'], dict(group='platform-runner', **{'cancel-in-progress': False}))
        self.assertEqual(measurement['needs'], 'request')
        self.assertEqual(measurement['runs-on'], build['runs-on'])
        self.assertEqual(measurement['timeout-minutes'], build['timeout-minutes'])
        self.assertEqual(measurement['steps'][1]['id'], 'policy')
        self.assertNotIn('if', measurement['steps'][1])
        upload = measurement['steps'][-1]
        self.assertEqual(upload['if'], "always() && steps.policy.outcome == 'success'")
        self.assertEqual(upload['with']['retention-days'], 90)
        self.assertEqual(upload['with']['path'], '${{ runner.temp }}/trail-measurement/')
        self.assertIn("github.run_attempt == 1", measurement['runs-on'])
        self.assertIn("github.actor == 'DimitryZH'", workflow['jobs']['request']['if'])

    @unittest.skipUnless(os.environ.get('TRAIL_SUPPLY_SOURCE'), 'Set TRAIL_SUPPLY_SOURCE to pinned offline checkout')
    def test_measurement_uses_existing_pinned_checkout_release_and_both_plans(self):
        source = Path(os.environ['TRAIL_SUPPLY_SOURCE'])
        path = self.request(real_source=source)
        self.invoke('validate', handoff=path, real_source=source)
        with patch.object(budget, 'preflight', return_value=dict(totalBytes=4096000000, availableBytes=3072000000,
                          requiredAvailableBytes=3489660928, status='failed', reason='insufficient-memory')), \
                patch.object(producer, 'publish') as publish, patch.object(budget, 'scope') as scope:
            output = self.invoke('measure', handoff=path, real_source=source)
        publish.assert_not_called()
        scope.assert_not_called()
        record = json.loads((output / 'cartservice.memory-measurement.json').read_bytes())
        self.assertEqual(record['status'], 'passed')
        self.assertEqual(producer.sha((output / 'full-plan.json').read_bytes()), trail.PROFILE['fullPlanSha256'])


if __name__ == '__main__':
    unittest.main()
