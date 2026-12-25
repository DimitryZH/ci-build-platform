"""No network: diagnostic fields must not carry subprocess-controlled text."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback
import unittest
from unittest.mock import patch
import yaml

from ci import git_diagnostics as diag, online_shop as producer, trail_supply as trail

SECRET = 'offline-secret-marker'
COMMAND = ['git', 'fetch', 'https://user:' + SECRET + '@example.invalid/repo']


def v4_details(stage, code, reason, stdout_bytes=None, stderr_bytes=None, truncated=None, prefixes=None):
    return dict(stage=stage, exitCode=code, category=reason, diagnosticVersion=4,
                stderrMessageIds=[] if stderr_bytes is not None else None,
                stderrPrefixes=prefixes if prefixes is not None else ([] if stderr_bytes is not None else None),
                stdoutBytes=stdout_bytes, stderrBytes=stderr_bytes, stderrScanTruncated=truncated)


class GitDiagnosticTests(unittest.TestCase):
    def test_failure_never_echoes_command_url_stdout_or_stderr(self):
        error = subprocess.CalledProcessError(128, COMMAND, output=SECRET.encode(),
            stderr=('fatal: Authentication failed for https://user:' + SECRET +
                    '@example.invalid/repo\nAuthorization: Bearer ' + SECRET +
                    '\n::error::' + SECRET + '\x1b[31m').encode())
        output = io.StringIO()
        with patch.object(diag.subprocess, 'run', side_effect=error), contextlib.redirect_stderr(output):
            try:
                producer.git(Path('.'), 'fetch', COMMAND[-1], stage='source-fetch')
            except diag.GitError as caught:
                rendered = str(caught) + ''.join(traceback.format_exception(caught))
                self.assertEqual(caught.details, v4_details('source-fetch', 128, 'authentication', len(error.stdout), len(error.stderr), False, ['fatal']))
            else:
                self.fail('Git failure was accepted')
        for forbidden in (SECRET, 'example.invalid', 'Authorization', '::error::', '\x1b'):
            self.assertNotIn(forbidden, rendered + output.getvalue())

    def test_fixed_categories_and_unknown_stderr(self):
        for stderr, category in [
            (b'Could not resolve host: secret.invalid', 'dns'),
            (b'SSL certificate problem: private certificate', 'tls'),
            (b'fatal: not our ref private-ref', 'missing-ref'),
            (b'Failed to connect to private-host', 'transport'),
            (b'fatal: detected dubious ownership private-path', 'local-repository'),
            (b'Unexpected private details \xff', 'unclassified'),
        ]:
            with self.subTest(category=category):
                self.assertEqual(diag.category(stderr), category)
        self.assertEqual(diag.category(None), 'unclassified')

    def test_stage_is_allowlisted_and_missing_git_is_safe(self):
        with patch.object(diag.subprocess, 'run') as execute:
            with self.assertRaisesRegex(ValueError, '^unsupported Git diagnostic stage$'):
                diag.run(COMMAND, stage=SECRET)
            execute.assert_not_called()
        with patch.object(diag.subprocess, 'run', side_effect=FileNotFoundError(SECRET)):
            with self.assertRaises(diag.GitError) as result:
                diag.run(COMMAND, stage='source-init')
            self.assertNotIn(SECRET, str(result.exception))
            self.assertEqual(result.exception.details['category'], 'process-unavailable')

    def test_success_bytes_and_batch_input_preserved(self):
        with patch.object(diag.subprocess, 'run', return_value=subprocess.CompletedProcess(COMMAND, 0, b'raw\0bytes')) as run:
            self.assertEqual(diag.run(COMMAND, input=b'object\n', stage='source-blobs'), b'raw\0bytes')
            self.assertEqual(run.call_args.kwargs['input'], b'object\n')
            self.assertTrue(run.call_args.kwargs['check'])

    def test_request_failure_emits_only_safe_record_before_capacity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event = root / 'event.json'
            event.write_text(json.dumps({'inputs': {'profile': trail.PROFILE['profile'], 'reviewed': True}}))
            output = root / 'output'
            error = diag.GitError('release-tag-fetch', 128, 'transport')
            with patch.object(sys, 'argv', ['trail', 'request', '--source', str(root / 'source'), '--output', str(output)]), \
                    patch.object(trail.os, 'environ', dict(trail.os.environ, GITHUB_EVENT_PATH=str(event))), \
                    patch.object(trail, 'policy', return_value={}), \
                    patch.object(producer, 'materialize', side_effect=error):
                with self.assertRaises(diag.GitError):
                    trail.main()
            self.assertEqual([p.name for p in output.iterdir()], ['failure.json'])
            record = json.loads((output / 'failure.json').read_bytes())
            self.assertEqual(record['git'], error.details)
            self.assertEqual(record['status'], 'failed')
            self.assertNotIn('cmd', record)

    def test_release_fetch_stages_are_distinct(self):
        with patch.object(producer, 'git', side_effect=diag.GitError('release-tag-fetch', 128, 'unclassified')) as git:
            with self.assertRaises(diag.GitError):
                trail.source_metadata(Path('.'))
            self.assertEqual(git.call_args.kwargs['stage'], 'release-tag-fetch')

    def test_immutable_source_planner_git_failure_is_safely_labeled(self):
        with patch.object(diag.subprocess, 'run', side_effect=subprocess.CalledProcessError(
                128, COMMAND, stderr=SECRET.encode())):
            with self.assertRaises(diag.GitError) as caught:
                with diag.operation('full-plan-git'):
                    subprocess.run(COMMAND, check=True)
        self.assertEqual(caught.exception.details['stage'], 'full-plan-git')
        self.assertNotIn(SECRET, str(caught.exception))

    def test_workflow_retains_only_failure_json_and_keeps_capacity_gated(self):
        root = Path(__file__).resolve().parents[1]
        workflow = yaml.safe_load((root / '.github/workflows/trail-supply.yml').read_text())
        steps = workflow['jobs']['request']['steps']
        diagnostic = next(s for s in steps if s.get('name') == 'Retain safe Git failure diagnostic')
        self.assertEqual(diagnostic['if'], 'failure()')
        self.assertEqual(diagnostic['with']['path'], '${{ runner.temp }}/trail-request/failure.json')
        self.assertEqual(diagnostic['with']['name'], 'trail-supply-request-failure-${{ github.run_id }}-1')
        capacity = next(s for s in steps if s.get('name') == 'Request reviewed capacity')
        self.assertNotIn('if', capacity)  # Default success() blocks a failed request.
        self.assertLess(steps.index(diagnostic), steps.index(capacity))
        self.assertEqual(workflow['jobs']['build']['needs'], 'request')


class ExtendedGitDiagnosticTests(unittest.TestCase):
    def test_http_rate_limit_and_server_response_forms(self):
        for stderr in (b'HTTP 429', b'HTTP/2 500', b'HTTP/1.1 599', b'HTTP code = 502',
                       b'fatal: The requested URL returned error: 503',
                       b'remote: Internal Server Error'):
            with self.subTest(stderr=stderr):
                self.assertEqual(diag.category(stderr), 'transport')

    def test_rpc_http2_and_incomplete_pack_forms(self):
        for stderr in (b'error: RPC failed; curl 56 Failure when receiving data',
                       b'error: curl 92 HTTP/2 stream was not closed cleanly',
                       b'fatal: early EOF', b'fetch-pack: unexpected disconnect while reading sideband packet',
                       b'fatal: protocol error: bad pack header'):
            with self.subTest(stderr=stderr):
                self.assertEqual(diag.category(stderr), 'transport')

    def test_explicit_filesystem_errors_precede_secondary_transport_symptoms(self):
        for stderr in (b'No space left on device', b'Disk quota exceeded', b'Read-only file system'):
            with self.subTest(stderr=stderr):
                self.assertEqual(diag.category(stderr + b'\nfatal: early EOF'), 'local-repository')
        self.assertEqual(diag.category(b'Authentication failed\nRPC failed; curl 22'), 'authentication')

    def test_prefix_tail_and_boundary_markers_are_found(self):
        for size in (8192, 16384, 16385, 65536):
            for stderr in (b'HTTP 502\n' + b'x' * size,
                           b'x' * size + b'\nfatal: EARLY EOF\xff'):
                with self.subTest(size=size, tail=stderr.startswith(b'x')):
                    self.assertEqual(diag.category(stderr), 'transport')
        # A marker across the midpoint of a short input must not be split/lost.
        self.assertEqual(diag.category(b'x' * 8188 + b' early EOF ' + b'x' * 100), 'transport')

    def test_omitted_middle_is_not_scanned_or_joined_into_a_marker(self):
        self.assertEqual(diag.category(b'x' * 8192 + b'early EOF' + b'x' * 8192), 'unclassified')
        self.assertEqual(diag.category(b'x' * 8187 + b'early' + b'x' * 20000 +
                                       b' eof' + b'x' * 8188), 'unclassified')

    def test_ambiguous_http_and_unknown_errors_stay_unclassified(self):
        for stderr in (None, b'', b'HTTP 403', b'The requested URL returned error: 401',
                       b'HTTP 404', b'HTTP 5000', 'HTTP 5\u0660\u0660'.encode(),
                       b'Unexpected private details\xff'):
            with self.subTest(stderr=stderr):
                self.assertEqual(diag.category(stderr), 'unclassified')

    def test_tail_classification_never_exports_subprocess_text_or_chaining(self):
        hostile = ('https://user:' + SECRET + '@example.invalid/private/ref\n'
                   'Authorization: Bearer ' + SECRET + '\nENV=' + SECRET + '\n'
                   '::error::' + SECRET + '\x00\x1b[31m\r\n').encode()
        for code, marker, expected in ((128, b'early EOF', 'transport'),
                                       (-9, b'No space left on device', 'local-repository'),
                                       (1, b'Unexpected private failure', 'unclassified')):
            error = subprocess.CalledProcessError(code, COMMAND, output=hostile,
                                                  stderr=hostile + b'x' * 20000 + hostile + marker)
            with self.subTest(code=code), tempfile.TemporaryDirectory() as directory:
                with patch.object(diag.subprocess, 'run', side_effect=error):
                    try:
                        diag.run(COMMAND, stage='handoff-fetch')
                    except diag.GitError as caught:
                        self.assertTrue(caught.__suppress_context__)
                        self.assertEqual(caught.details, v4_details('handoff-fetch', code, expected, len(error.stdout), len(error.stderr), True))
                        rendered = ''.join(traceback.format_exception(caught))
                        producer.record_failure(Path(directory), caught)
                    else:
                        self.fail('Git failure accepted')
                record = json.loads((Path(directory) / 'failure.json').read_bytes())
                self.assertEqual(set(record), {'status', 'errorType', 'diagnostic', 'git'})
                self.assertEqual(set(record['git']), {'stage', 'exitCode', 'category', 'diagnosticVersion', 'stdoutBytes', 'stderrBytes', 'stderrScanTruncated', 'stderrPrefixes', 'stderrMessageIds'})
                for forbidden in (SECRET, 'example.invalid', 'Authorization', 'ENV=', '::error::',
                                  '\x1b', '\x00', 'CalledProcessError', 'early EOF', 'No space left'):
                    self.assertNotIn(forbidden, rendered + json.dumps(record))

    def test_handoff_fetch_tail_failure_emits_only_safe_request_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event, output = root / 'event.json', root / 'output'
            event.write_text(json.dumps({'inputs': {'profile': trail.COMPONENT_PROFILE['profile'],
                                                    'components': 'cartservice', 'reviewed': True}}))
            failure = subprocess.CalledProcessError(128, COMMAND, output=SECRET.encode(),
                         stderr=SECRET.encode() + b'x' * 20000 + b'\nremote: Internal Server Error')
            with patch.object(sys, 'argv', ['trail', 'request', '--source', str(root / 'source'), '--output', str(output)]), \
                    patch.object(trail.os, 'environ', dict(trail.os.environ, GITHUB_EVENT_PATH=str(event))), \
                    patch.object(trail, 'policy', return_value={}), \
                    patch.object(producer, 'materialize'), \
                    patch.object(diag.subprocess, 'run', side_effect=[subprocess.CompletedProcess([], 0, b''), failure]) as run, \
                    patch.object(trail, 'plans') as plans:
                with self.assertRaises(diag.GitError) as caught:
                    trail.main()
                self.assertEqual(run.call_count, 2)  # No retry of the failing fetch.
                plans.assert_not_called()
            self.assertEqual(caught.exception.details, v4_details('handoff-fetch', 128, 'transport', len(failure.stdout), len(failure.stderr), True, ['remote']))
            self.assertEqual([p.name for p in output.iterdir()], ['failure.json'])
            record = json.loads((output / 'failure.json').read_bytes())
            self.assertEqual(record['git'], caught.exception.details)
            self.assertEqual(record['status'], 'failed')
            self.assertNotIn(SECRET, json.dumps(record))


class GitCaptureTests(unittest.TestCase):
    def failure(self, stdout, stderr, stage='handoff-fetch'):
        error = subprocess.CalledProcessError(128, COMMAND, output=stdout, stderr=stderr)
        with patch.object(diag.subprocess, 'run', side_effect=error) as execute:
            with self.assertRaises(diag.GitError) as caught:
                diag.run(COMMAND, stage=stage)
        execute.assert_called_once()
        self.assertTrue(caught.exception.__suppress_context__)
        return caught.exception

    def test_unavailable_empty_and_present_capture_are_distinct(self):
        for stdout, stderr, out_size, err_size, truncated in (
                (None, None, None, None, None), (b'', b'', 0, 0, False),
                (b'private', b'unknown private error', 7, 21, False)):
            with self.subTest(out_size=out_size, err_size=err_size):
                error = self.failure(stdout, stderr)
                self.assertEqual(error.details, v4_details('handoff-fetch', 128, 'unclassified',
                                                          out_size, err_size, truncated))
                self.assertEqual(str(error), 'Git operation failed: stage=handoff-fetch, exitCode=128, category=unclassified')

    def test_scan_boundary_reports_actual_omission(self):
        for size, truncated in ((16384, False), (16385, True)):
            with self.subTest(size=size):
                error = self.failure(b'', b'x' * size)
                self.assertEqual(error.details, v4_details('handoff-fetch', 128, 'unclassified',
                                                          0, size, truncated))

    def test_omitted_middle_does_not_become_a_classification(self):
        stderr = b'x' * 8192 + b'early EOF' + b'x' * 8192
        error = self.failure(None, stderr)
        self.assertEqual(error.details, v4_details('handoff-fetch', 128, 'unclassified',
                                                  None, 16393, True))
        self.assertEqual(self.failure(None, b'x' * 20000 + b'early EOF').details['category'], 'transport')

    def test_legacy_constructor_and_artifact_stay_v1(self):
        error = diag.GitError('handoff-fetch', 128, 'unclassified')
        expected = dict(stage='handoff-fetch', exitCode=128, category='unclassified')
        self.assertEqual(error.details, expected)
        with tempfile.TemporaryDirectory() as directory:
            producer.record_failure(Path(directory), error)
            self.assertEqual(json.loads((Path(directory) / 'failure.json').read_bytes())['git'], expected)

    def test_nonbyte_capture_is_unknown_without_coercion(self):
        class Hostile:
            def __str__(self):
                raise AssertionError('Subprocess-controlled text was coerced')

            def __len__(self):
                raise AssertionError('Unknown capture object was measured')

        for value in (Hostile(), SECRET, bytearray(SECRET.encode())):
            with self.subTest(capture_type=type(value).__name__):
                self.assertEqual(self.failure(value, value).details,
                                 v4_details('handoff-fetch', 128, 'unclassified'))

    def test_spawn_failure_v3_has_null_exit_and_capture(self):
        for error in (FileNotFoundError(SECRET), PermissionError(SECRET)):
            with self.subTest(error=type(error).__name__), \
                    patch.object(diag.subprocess, 'run', side_effect=error):
                with self.assertRaises(diag.GitError) as caught:
                    diag.run(COMMAND, stage='source-init')
                self.assertEqual(caught.exception.details, v4_details('source-init', None, 'process-unavailable'))
                self.assertNotIn(SECRET, ''.join(traceback.format_exception(caught.exception)))

    def test_request_v3_failure_blocks_payload_plans_and_publication(self):
        hostile = ('https://user:' + SECRET + '@example.invalid/ref\nAuthorization: Bearer ' +
                   SECRET + '\n::error::\x00\x1b').encode()
        failure = subprocess.CalledProcessError(128, COMMAND, output=hostile, stderr=hostile)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event, output = root / 'event.json', root / 'output'
            event.write_text(json.dumps({'inputs': {'mode': 'acceptance', 'profile': trail.COMPONENT_PROFILE['profile'],
                                                    'components': 'currencyservice', 'reviewed': True}}))
            with patch.object(sys, 'argv', ['trail', 'request', '--source', str(root / 'source'), '--output', str(output)]), \
                    patch.object(trail.os, 'environ', dict(trail.os.environ, GITHUB_EVENT_PATH=str(event))), \
                    patch.object(trail, 'policy', return_value={}), patch.object(producer, 'materialize'), \
                    patch.object(diag.subprocess, 'run', side_effect=[subprocess.CompletedProcess([], 0, b''), failure]) as run, \
                    patch.object(trail, 'plans') as plans, patch.object(trail, 'controller_request') as payload, \
                    patch.object(producer, 'publish') as publish:
                with self.assertRaises(diag.GitError) as caught:
                    trail.main()
                self.assertEqual(run.call_count, 2)  # release-tag fetch, then failed handoff; no retry.
                plans.assert_not_called()
                payload.assert_not_called()
                publish.assert_not_called()
            self.assertEqual([p.name for p in output.iterdir()], ['failure.json'])
            record = json.loads((output / 'failure.json').read_bytes())
            self.assertEqual(set(record), {'status', 'errorType', 'diagnostic', 'git'})
            self.assertEqual(record['git'], v4_details('handoff-fetch', 128, 'unclassified',
                                                     len(hostile), len(hostile), False))
            rendered = str(caught.exception) + ''.join(traceback.format_exception(caught.exception)) + json.dumps(record)
            for forbidden in (SECRET, 'example.invalid', 'Authorization', '::error::', '\x00', '\x1b', 'CalledProcessError'):
                self.assertNotIn(forbidden, rendered)

    def test_planner_uncaptured_stderr_remains_unknown(self):
        for stage in ('full-plan-git', 'selection-plan-git'):
            with self.subTest(stage=stage):
                error = self.failure(b'private output', None, stage)
                self.assertEqual(error.details, v4_details(stage, 128, 'unclassified', 14, None, None))


class GitPrefixV3Tests(unittest.TestCase):
    def test_only_literal_ascii_line_prefixes_are_sorted_and_unique(self):
        raw = (b'remote: private\nerror: private\nfatal: private\nfatal: duplicate\n'
               b' fatal: indented\nFATAL: uppercase\nxfatal: embedded\n'
               b'\x1b[31merror: colored\rremote: carriage')
        self.assertEqual(diag.stderr_prefixes(raw), ['error', 'fatal', 'remote'])
        for raw in (b'', b'unknown', b' fatal: x', b'FATAL: x', b'xfatal: x',
                    b'\x1b[31merror: x', b'x\rremote: x'):
            with self.subTest(raw=raw):
                self.assertEqual(diag.stderr_prefixes(raw), [])

    def test_actual_line_boundary_at_tail_window_is_required(self):
        tail = b'fatal: private' + b'x' * (8192 - len(b'fatal: private'))
        self.assertEqual(diag.stderr_prefixes(b'x' * 8192 + b'x' + tail), [])
        self.assertEqual(diag.stderr_prefixes(b'x' * 8192 + b'\n' + tail), ['fatal'])
        self.assertEqual(diag.stderr_prefixes(b'x' * 20000 + b'\nfatal: private'), ['fatal'])

    def test_tail_window_leading_lf_establishes_label_boundary(self):
        for label in (b'fatal', b'error', b'remote'):
            with self.subTest(label=label):
                head = b'\n' + label + b': private'
                tail = head + b'x' * (8192 - len(head))
                raw = b'x' * 8193 + tail
                self.assertEqual(raw[-8192], 10)
                self.assertNotEqual(raw[-8193], 10)
                self.assertEqual(diag.stderr_prefixes(raw), [label.decode('ascii')])
                # A label at the window edge without an original LF stays invalid.
                false_tail = label + b':' + b'x' * (8191 - len(label))
                self.assertEqual(diag.stderr_prefixes(b'x' * 8193 + false_tail), [])

    def test_full_capture_boundary_and_omitted_middle(self):
        for size in (16384, 16385):
            raw = b'x' * 8189 + b'\nfatal: private\n'
            raw += b'x' * (size - len(raw))
            self.assertEqual(diag.stderr_prefixes(raw), ['fatal'] if size == 16384 else [])
        self.assertEqual(diag.stderr_prefixes(b'x' * 8189 + b'\nfa' + b'x' * 20000 +
                                             b'tal:' + b'x' * 8188), [])

    def test_v2_constructor_and_artifact_remain_unchanged(self):
        error = diag.GitError('handoff-fetch', 128, 'unclassified', stdout=b'', stderr=b'fatal: private')
        self.assertEqual(error.details, dict(stage='handoff-fetch', exitCode=128,
            category='unclassified', diagnosticVersion=2, stdoutBytes=0, stderrBytes=14,
            stderrScanTruncated=False))
        with tempfile.TemporaryDirectory() as directory:
            producer.record_failure(Path(directory), error)
            self.assertEqual(json.loads((Path(directory) / 'failure.json').read_bytes())['git'], error.details)

    def test_v3_artifact_and_traceback_export_only_fixed_labels(self):
        raw = ('fatal: https://user:' + SECRET + '@example.invalid/ref\n'
               'error: Authorization: Bearer ' + SECRET + '\nremote: ::error::' + SECRET + '\x00\x1b').encode()
        failure = subprocess.CalledProcessError(128, COMMAND, output=raw, stderr=raw)
        with tempfile.TemporaryDirectory() as directory, patch.object(diag.subprocess, 'run', side_effect=failure):
            try:
                diag.run(COMMAND, stage='handoff-fetch')
            except diag.GitError as error:
                self.assertEqual(error.details['diagnosticVersion'], 4)
                self.assertEqual(error.details['stderrPrefixes'], ['error', 'fatal', 'remote'])
                self.assertEqual(error.details['category'], 'unclassified')
                self.assertTrue(error.__suppress_context__)
                producer.record_failure(Path(directory), error)
                rendered = ''.join(traceback.format_exception(error)) + (Path(directory) / 'failure.json').read_text()
            else:
                self.fail('Git failure accepted')
        for forbidden in (SECRET, 'example.invalid', 'Authorization', '::error::', '\x00', '\x1b', 'CalledProcessError'):
            self.assertNotIn(forbidden, rendered)


class GitMessageV4Tests(unittest.TestCase):
    TEMPLATES = (
        (b'fatal: unable to access ', 'url-access-failed'),
        (b'fatal: Could not read from remote repository.', 'remote-read-failed'),
        (b'fatal: fetch-pack: invalid index-pack output', 'pack-output-invalid'),
    )

    def test_closed_message_ids_are_sorted_unique_and_category_unchanged(self):
        raw = b'\n'.join(t + b' private details' for t, _ in self.TEMPLATES) * 2
        self.assertEqual(diag.stderr_message_ids(raw),
                         ['pack-output-invalid', 'remote-read-failed', 'url-access-failed'])
        self.assertEqual(diag.category(raw), 'unclassified')
        self.assertEqual(diag.category(raw + b'\nAuthentication failed'), 'authentication')

    def test_templates_require_original_boundaries_in_both_windows(self):
        for template, identifier in self.TEMPLATES:
            with self.subTest(identifier=identifier):
                for first in (template, b'\n' + template):
                    tail = first + b'x' * (8192 - len(first))
                    prefix = b'x' * 8193
                    expected = [identifier] if first.startswith(b'\n') else []
                    self.assertEqual(diag.stderr_message_ids(prefix + tail), expected)
                    if not first.startswith(b'\n'):
                        self.assertEqual(diag.stderr_message_ids(b'x' * 8192 + b'\n' + tail), [identifier])
                self.assertEqual(diag.stderr_message_ids(template + b'x' * 20000), [identifier])
                self.assertEqual(diag.stderr_message_ids(b'x' * 20000 + b'\n' + template), [identifier])

    def test_full_capture_boundary_and_omission_never_manufacture_templates(self):
        for template, identifier in self.TEMPLATES:
            for size in (16384, 16385):
                raw = b'x' * 8189 + b'\n' + template
                raw += b'x' * (size - len(raw))
                self.assertEqual(diag.stderr_message_ids(raw), [identifier] if size == 16384 else [])
            self.assertEqual(diag.stderr_message_ids(b'x' * 8192 + b'\n' + template + b'x' * 8192), [])
            split = 8
            raw = b'x' * (8192 - split) + template[:split] + b'x' * 20000 + template[split:]
            raw += b'x' * (8192 - len(template[split:]))
            self.assertEqual(diag.stderr_message_ids(raw), [])

    def test_unknown_and_nonbyte_capture_are_not_coerced(self):
        class Hostile:
            def __str__(self):
                raise AssertionError('coercion')
            def __len__(self):
                raise AssertionError('measurement')
        for value in (None, Hostile(), 'fatal: unable to access ', bytearray(b'fatal: unable to access ')):
            self.assertIsNone(diag.stderr_message_ids(value))
        for raw in (b'', b'fatal: unknown', b' fatal: unable to access ',
                    b'FATAL: unable to access ', b'\x1b[31mfatal: unable to access ',
                    b'x\rfatal: unable to access ', b'fatal: Could not read from remote repositoryX'):
            self.assertEqual(diag.stderr_message_ids(raw), [])

    def test_message_ids_never_export_suffixes_or_exception_context(self):
        hostile = ('https://user:' + SECRET + '@example.invalid/private/ref\n'
                   'Authorization: Bearer ' + SECRET + '\nENV=' + SECRET + '\n::error::\x00\x1b').encode()
        for template, identifier in self.TEMPLATES:
            failure = subprocess.CalledProcessError(128, COMMAND, output=hostile, stderr=template + hostile)
            with self.subTest(identifier=identifier), tempfile.TemporaryDirectory() as directory, \
                    patch.object(diag.subprocess, 'run', side_effect=failure):
                try:
                    diag.run(COMMAND, stage='handoff-fetch')
                except diag.GitError as error:
                    self.assertEqual(error.details['diagnosticVersion'], 4)
                    self.assertEqual(error.details['stderrMessageIds'], [identifier])
                    self.assertEqual(error.details['category'], 'unclassified')
                    self.assertTrue(error.__suppress_context__)
                    producer.record_failure(Path(directory), error)
                    rendered = ''.join(traceback.format_exception(error)) + (Path(directory) / 'failure.json').read_text()
                else:
                    self.fail('failure accepted')
                for forbidden in (SECRET, 'example.invalid', 'Authorization', 'ENV=', '::error::',
                                  '\x00', '\x1b', 'CalledProcessError', template.decode()):
                    self.assertNotIn(forbidden, rendered)

    def test_explicit_v3_constructor_remains_v3_and_has_no_message_ids(self):
        error = diag.GitError('handoff-fetch', 128, 'unclassified', stdout=b'',
                             stderr=b'fatal: unable to access private', include_prefixes=True)
        self.assertEqual(error.details, dict(stage='handoff-fetch', exitCode=128, category='unclassified',
            diagnosticVersion=3, stdoutBytes=0, stderrBytes=31, stderrScanTruncated=False, stderrPrefixes=['fatal']))
        with tempfile.TemporaryDirectory() as directory:
            producer.record_failure(Path(directory), error)
            self.assertEqual(json.loads((Path(directory) / 'failure.json').read_bytes())['git'], error.details)


@unittest.skipUnless(os.environ.get('TRAIL_SUPPLY_SOURCE'), 'Set TRAIL_SUPPLY_SOURCE to a pinned offline checkout')
class PinnedPlannerSpawnTests(unittest.TestCase):
    def exercise(self, failing_call, stage):
        source = Path(os.environ['TRAIL_SUPPLY_SOURCE']).resolve()
        original = trail.importlib.util.module_from_spec
        for error_type in (FileNotFoundError, PermissionError, OSError):
            with self.subTest(stage=stage, error=error_type.__name__), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                event = root / 'event.json'
                event.write_text(json.dumps({'inputs': {'profile': trail.PROFILE['profile'], 'reviewed': True}}))
                output = root / 'output'
                calls = []

                def module_from_spec(spec):
                    module = original(spec)
                    real_exec = spec.loader.exec_module

                    def execute(target):
                        real_exec(target)
                        real_plan = target.plan

                        def plan(*args, **kwargs):
                            calls.append(len(calls) + 1)
                            if len(calls) == failing_call:
                                # Inject at the real pinned planner's Git spawn,
                                # after ordinary checkout verification passed.
                                with patch.object(target.subprocess, 'check_output', side_effect=error_type(SECRET)):
                                    return real_plan(*args, **kwargs)
                            return real_plan(*args, **kwargs)

                        target.plan = plan

                    spec.loader.exec_module = execute
                    return module

                with patch.object(sys, 'argv', ['trail', 'request', '--source', str(source), '--output', str(output)]), \
                        patch.object(trail.os, 'environ', dict(trail.os.environ, GITHUB_EVENT_PATH=str(event))), \
                        patch.object(trail, 'policy', return_value={}), \
                        patch.object(producer, 'materialize'), \
                        patch.object(trail, 'source_metadata'), \
                        patch.object(trail.importlib.util, 'module_from_spec', side_effect=module_from_spec):
                    try:
                        trail.main()
                    except diag.GitError as error:
                        rendered = ''.join(traceback.format_exception(error))
                        self.assertEqual(error.details, v4_details(stage, None, 'process-unavailable'))
                        self.assertTrue(error.__suppress_context__)
                    else:
                        self.fail('Planner spawn failure did not fail the request safely')
                self.assertEqual(len(calls), failing_call)
                self.assertEqual([p.name for p in output.iterdir()], ['failure.json'])
                record = json.loads((output / 'failure.json').read_bytes())
                self.assertEqual(record['git'], v4_details(stage, None, 'process-unavailable'))
                self.assertEqual(record['status'], 'failed')
                self.assertNotIn(SECRET, rendered + json.dumps(record))

    def test_full_planner_spawn_failure_retains_safe_request_artifact(self):
        self.exercise(1, 'full-plan-git')

    def test_selection_planner_spawn_failure_retains_safe_request_artifact(self):
        self.exercise(2, 'selection-plan-git')
