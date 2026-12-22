"""Platform controller tests; no application integration or real cloud calls."""
import importlib.util
import os
from pathlib import Path
import subprocess
import threading
import unittest
import urllib.error
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('controller', ROOT / 'cloudrun-controller/app/app.py')
controller = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controller)


def settings():
    return dict(GITHUB_CONTROLLER_TOKEN='test-shared', GITHUB_PAT='test-pat',
        TRUSTED_WORKFLOWS_APPROVED='true', PROJECT_ID='test-project',
        RUNNER_STATE_BUCKET='test-state', RUNNER_STATE_PREFIX='runner/dev',
        TF_VAR_project_id='test-project', TF_VAR_region='us-central1',
        TF_VAR_zone='us-central1-a', TF_VAR_environment='dev',
        TF_VAR_service_account_email='runner@test-project.iam.gserviceaccount.com',
        TF_VAR_subnetwork='projects/test-project/regions/us-central1/subnetworks/ci',
        TF_VAR_github_org='DimitryZH', TF_VAR_github_repo='ci-build-platform',
        APPROVED_WORKLOAD_SHA='a' * 40)


class FakeCloud:
    def __init__(self):
        self.lease = threading.Lock()
        self.vm = None
        self.tokens = 0
        self.released = 0
        self.claimed = set()

    def validate_request(self, body):
        if not isinstance(body, dict):
            raise controller.UntrustedRequest()

    def claim_run(self, run_id):
        if run_id in self.claimed:
            raise controller.Busy()
        self.claimed.add(run_id)

    def acquire(self):
        if not self.lease.acquire(blocking=False):
            raise controller.Busy()
        return '1'

    def release(self, generation):
        self.released += 1
        self.lease.release()

    def status(self):
        return self.vm

    def registration_tokens(self):
        self.tokens += 1
        return ('short-registration', 'short-removal')

    def access_token(self):
        return 'short-cloud'


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.config = settings()
        self.cloud = FakeCloud()
        self.tf = Mock()
        self.headers = {'X-Controller-Token': 'test-shared'}
        self.run_id = 0

    def client(self):
        client = controller.create_app(self.config, self.cloud, self.tf).test_client()
        original_post = client.post
        def post(*args, **kwargs):
            if 'json' not in kwargs and 'data' not in kwargs:
                self.run_id += 1
                kwargs['json'] = {'run_id': self.run_id, 'workload_sha': 'a' * 40}
            return original_post(*args, **kwargs)
        client.post = post
        return client

    def test_missing_empty_wrong_and_non_ascii_headers_do_not_provision(self):
        for token in (None, '', ' ', 'incorrect', '\u00e9'):
            headers = {} if token is None else {'X-Controller-Token': token}
            self.assertEqual(self.client().post('/run', headers=headers).status_code, 401)
        self.tf.provision.assert_not_called()
        self.assertEqual(self.cloud.tokens, 0)

    def test_missing_empty_server_token_fails_closed(self):
        for token in ('', ' '):
            self.config['GITHUB_CONTROLLER_TOKEN'] = token
            self.assertEqual(self.client().post('/run').status_code, 401)
        del self.config['GITHUB_CONTROLLER_TOKEN']
        self.assertEqual(self.client().post('/run').status_code, 401)
        self.tf.provision.assert_not_called()

    def test_trusted_workflow_gate_defaults_closed(self):
        del self.config['TRUSTED_WORKFLOWS_APPROVED']
        self.assertEqual(self.client().post('/run', headers=self.headers).status_code, 503)
        self.tf.provision.assert_not_called()

    def test_sequential_requests_after_self_delete_and_stopped_failure(self):
        self.tf.provision.side_effect = lambda *_: setattr(self.cloud, 'vm', 'RUNNING')
        self.assertEqual(self.client().post('/run', headers=self.headers).status_code, 200)
        self.assertEqual(self.client().post('/run', headers=self.headers).status_code, 409)
        self.cloud.vm = None  # successful guest cleanup / GCE DELETE backstop
        self.assertEqual(self.client().post('/run', headers=self.headers).status_code, 200)
        self.cloud.vm = 'TERMINATED'  # next apply must replace rather than reuse disk
        self.assertEqual(self.client().post('/run', headers=self.headers).status_code, 200)
        self.assertEqual(self.tf.provision.call_count, 3)

    def test_distributed_lease_prevents_two_controller_instances(self):
        entered, release = threading.Event(), threading.Event()
        def provision(*_):
            entered.set()
            self.assertTrue(release.wait(5))
            self.cloud.vm = 'RUNNING'
        self.tf.provision.side_effect = provision
        responses = []
        def first():
            responses.append(self.client().post('/run', headers=self.headers).status_code)
        thread = threading.Thread(target=first)
        thread.start()
        self.assertTrue(entered.wait(5))
        try:
            self.assertEqual(self.client().post('/run', headers=self.headers).status_code, 409)
        finally:
            release.set()
            thread.join(5)
        self.assertEqual(responses, [200])
        self.assertEqual(self.cloud.released, 1)

    def test_timeout_failure_redaction_and_lease_release(self):
        for error, code in [(subprocess.TimeoutExpired('test-pat', 1), 504),
                            (TimeoutError('test-pat'), 504),
                            (RuntimeError('test-pat'), 500)]:
            self.tf.provision.side_effect = error
            response = self.client().post('/run', headers=self.headers)
            self.assertEqual(response.status_code, code)
            self.assertNotIn('test-pat', response.text)
            self.assertFalse(self.cloud.lease.locked())

    def test_bad_project_or_platform_state_never_provisions(self):
        for key, value in [('PROJECT_ID', 'wrong-project'), ('RUNNER_STATE_PREFIX', 'platform/dev')]:
            self.config = settings() | {key: value}
            self.assertEqual(self.client().post('/run', headers=self.headers).status_code, 500)
        self.tf.provision.assert_not_called()

    def test_replayed_run_id_never_provisions_twice(self):
        body = {'run_id': 123, 'workload_sha': 'a' * 40}
        self.assertEqual(self.client().post('/run', headers=self.headers, json=body).status_code, 200)
        self.assertEqual(self.client().post('/run', headers=self.headers, json=body).status_code, 409)
        self.assertEqual(self.tf.provision.call_count, 1)

    def test_invalid_owner_policy_rejected_before_lease(self):
        self.cloud.validate_request = Mock(side_effect=controller.UntrustedRequest)
        self.cloud.acquire = Mock()
        self.assertEqual(self.client().post('/run', headers=self.headers).status_code, 403)
        self.cloud.acquire.assert_not_called()
        self.tf.provision.assert_not_called()

    def test_no_pat_or_shared_secret_in_terraform_process(self):
        process = Mock()
        process.wait.return_value = 0
        process.__enter__ = Mock(return_value=process)
        process.__exit__ = Mock(return_value=False)
        # Replacing the mapping avoids dropping inherited empty Git config values
        # when patch.dict restores the Windows process environment.
        with patch.object(controller.os, 'environ', dict(os.environ) | {
                'GITHUB_PAT': 'inherited-pat', 'TF_LOG': 'TRACE', 'TF_VAR_machine_type': 'e2-medium',
                'TF_CLI_ARGS': '-var=machine_type=e2-medium'}), \
                patch.object(controller.subprocess, 'Popen', return_value=process) as popen:
            controller.Terraform().provision(self.config | {'TF_VAR_machine_type': 'e2-medium'}, self.cloud, ('reg', 'remove'))
        self.assertEqual(popen.call_count, 2)
        for call in popen.call_args_list:
            env = call.kwargs['env']
            self.assertNotIn('GITHUB_PAT', env)
            self.assertNotIn('GITHUB_CONTROLLER_TOKEN', env)
            self.assertNotIn('TF_LOG', env)
            self.assertNotIn('TF_VAR_machine_type', env)
            self.assertNotIn('TF_CLI_ARGS', env)
            self.assertEqual(call.kwargs['cwd'], Path('/workspace/terraform/runner'))
        self.assertIn('-replace=google_compute_instance.runner', popen.call_args.args[0])
        self.assertIn('-lock-timeout=30s', popen.call_args.args[0])

    def test_process_group_killed_on_timeout(self):
        process = Mock(pid=123)
        process.wait.side_effect = [subprocess.TimeoutExpired('terraform', 1), 0]
        process.__enter__ = Mock(return_value=process)
        process.__exit__ = Mock(return_value=False)
        with patch.object(controller.subprocess, 'Popen', return_value=process), \
                patch.object(controller.os, 'killpg', create=True) as kill:
            with self.assertRaises(subprocess.TimeoutExpired):
                controller.Terraform().provision(self.config, self.cloud, ('reg', 'remove'))
        kill.assert_called_once_with(123, controller.signal.SIGTERM)

    def test_github_time_is_not_added_to_terraform_budget(self):
        self.cloud.deadline = 100
        process = Mock()
        process.wait.return_value = 0
        process.__enter__ = Mock(return_value=process)
        process.__exit__ = Mock(return_value=False)
        with patch.object(controller.time, 'monotonic', side_effect=[0, 0, 101]), \
                patch.object(controller.subprocess, 'Popen', return_value=process) as popen:
            with self.assertRaises(TimeoutError):
                controller.Terraform().provision(self.config, self.cloud, ('reg', 'remove'))
        self.assertEqual(popen.call_count, 1)
        self.assertEqual(process.wait.call_args.kwargs['timeout'], 100)


class CloudBoundaryTests(unittest.TestCase):
    def test_expired_request_cannot_call_github(self):
        cloud = controller.Cloud(settings())
        cloud.deadline = 0
        with patch.object(controller.urllib.request, 'urlopen') as urlopen:
            with self.assertRaises(TimeoutError):
                cloud.call('https://api.github.com/test', github=True)
        urlopen.assert_not_called()

    def test_cleanup_has_bounded_allowance_after_deadline(self):
        cloud = controller.Cloud(settings())
        cloud.deadline = 0
        response = Mock()
        response.read.return_value = b'{}'
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        with patch.object(cloud, 'access_token', return_value='short-token'), \
                patch.object(controller.urllib.request, 'urlopen', return_value=response) as urlopen:
            cloud.release('42')
        self.assertEqual(urlopen.call_args.kwargs['timeout'], 10)

    def test_lease_uses_generation_preconditions_for_create_and_delete(self):
        cloud = controller.Cloud(settings())
        with patch.object(cloud, 'call', return_value={'generation':'42'}) as call:
            self.assertEqual(cloud.acquire(), '42')
            self.assertIn('ifGenerationMatch=0', call.call_args.args[0])
            self.assertIn('name=runner%2Fdev%2Frequest.lock', call.call_args.args[0])
            cloud.release('42')
            self.assertIn('ifGenerationMatch=42', call.call_args.args[0])

    def test_cloud_lease_conflict_is_busy_but_permission_failure_is_not(self):
        cloud = controller.Cloud(settings())
        for code, exception in [(412, controller.Busy), (403, urllib.error.HTTPError)]:
            with patch.object(cloud, 'call', side_effect=urllib.error.HTTPError('fake',code,'failure',{},None)):
                with self.assertRaises(exception):
                    cloud.acquire()

    def test_only_matching_offline_registration_removed(self):
        cloud = controller.Cloud(settings())
        responses = [{'runners':[
            {'id':1,'name':'unrelated','status':'offline','busy':False},
            {'id':2,'name':'gce-runner-dev','status':'offline','busy':False}]},
            {}, {'token':'short-reg'}, {'token':'short-remove'}]
        with patch.object(cloud, 'call', side_effect=responses) as call:
            self.assertEqual(cloud.registration_tokens(), ('short-reg','short-remove'))
        self.assertTrue(call.call_args_list[1].args[0].endswith('/2'))
        self.assertEqual(call.call_args_list[1].args[1], 'DELETE')
        self.assertEqual(call.call_count,4)

    def test_active_registration_blocks_new_tokens(self):
        cloud = controller.Cloud(settings())
        with patch.object(cloud, 'call', return_value={'runners':[
                {'id':1,'name':'gce-runner-dev','status':'online','busy':False}]}) as call:
            with self.assertRaises(controller.Busy):
                cloud.registration_tokens()
        self.assertEqual(call.call_count,1)


if __name__ == '__main__':
    unittest.main()
