"""No network: diagnostic fields must not carry subprocess-controlled text."""
import contextlib
import io
import json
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
                self.assertEqual(caught.details, dict(stage='source-fetch', exitCode=128, category='authentication'))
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
            event.write_text('{"inputs": {}}')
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
