"""Attack-path regression tests for the single public owner-only execution model."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

import yaml
from ci import owner_execution

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('owner_controller', ROOT/'cloudrun-controller/app/app.py')
controller = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controller)
SHA = 'a' * 40
TOOLING_SHA = 'b' * 40


def config():
    return dict(PROJECT_ID='test-project', TF_VAR_zone='us-central1-a', TF_VAR_environment='dev',
        RUNNER_STATE_BUCKET='test-state', RUNNER_STATE_PREFIX='runner/dev',
        TF_VAR_github_org='DimitryZH', TF_VAR_github_repo='ci-build-platform',
        APPROVED_WORKLOAD_SHA=SHA, APPROVED_WORKFLOW_SHA=TOOLING_SHA)


def responses():
    return [dict(full_name='DimitryZH/ci-build-platform', visibility='public', default_branch='main',
                 owner=dict(login='DimitryZH', type='User'), has_pull_requests=True,
                 pull_request_creation_policy='collaborators_only'),
        dict(approval_policy='all_external_contributors'),
        [dict(login='DimitryZH', permissions=dict(admin=True))], [],
        dict(id=123, event='workflow_dispatch', run_attempt=1, status='in_progress',
             actor=dict(login='DimitryZH'), triggering_actor=dict(login='DimitryZH'),
             repository=dict(full_name='DimitryZH/ci-build-platform'),
             head_repository=dict(full_name='DimitryZH/ci-build-platform'),
             path='.github/workflows/platform-smoke.yml', head_branch='main', head_sha=TOOLING_SHA),
        dict(commit=dict(sha=TOOLING_SHA))]


class ControllerOwnerPolicyTests(unittest.TestCase):
    def check(self, api_responses=None, body=None, configuration=None):
        cloud = controller.Cloud(configuration or config())
        with patch.object(cloud, 'call', side_effect=api_responses or responses()) as call:
            cloud.validate_request(body if body is not None else dict(run_id=123, workload_sha=SHA))
        self.assertEqual(call.call_count, 6)

    def test_exact_owner_run_and_pinned_workload(self):
        self.check()

    def test_missing_pin_or_selected_wrong_sha_never_reaches_api(self):
        for pin in ('', 'main', 'A' * 40):
            cloud = controller.Cloud(config() | {'APPROVED_WORKLOAD_SHA': pin})
            with patch.object(cloud, 'call') as call:
                with self.assertRaises(controller.UntrustedRequest):
                    cloud.validate_request(dict(run_id=123, workload_sha=SHA))
            call.assert_not_called()
        with self.assertRaises(controller.UntrustedRequest):
            self.check(body=dict(run_id=123, workload_sha='c' * 40))

    def test_nonowner_actor_or_rerunner_is_rejected(self):
        for field in ('actor', 'triggering_actor'):
            data = responses()
            data[4][field] = dict(login='external')
            with self.assertRaises(controller.UntrustedRequest):
                self.check(data)

    def test_current_main_is_not_itself_an_approved_workflow_revision(self):
        data = responses()
        data[4]['head_sha'] = 'c' * 40
        data[5]['commit']['sha'] = 'c' * 40
        with self.assertRaises(controller.UntrustedRequest):
            self.check(data)
        with self.assertRaises(controller.UntrustedRequest):
            self.check(configuration=config() | {'APPROVED_WORKFLOW_SHA': ''})

    def test_extra_collaborator_or_invitation_fails_closed(self):
        for index, value in [(2, [dict(login='DimitryZH', permissions=dict(admin=True)), dict(login='external')]),
                             (3, [dict(invitee=dict(login='external'))])]:
            data = responses()
            data[index] = value
            with self.assertRaises(controller.UntrustedRequest):
                self.check(data)

    def test_settings_regression_rejected(self):
        for index, field, value in [(0,'pull_request_creation_policy','all'),
                                    (0,'has_pull_requests',False),
                                    (1,'approval_policy','first_time_contributors')]:
            data = responses()
            data[index][field] = value
            with self.assertRaises(controller.UntrustedRequest):
                self.check(data)

    def test_pr_target_comments_reusable_and_artifact_chain_events_rejected(self):
        for event in ('pull_request','pull_request_target','workflow_run','issue_comment',
                      'issues','discussion_comment','workflow_call','repository_dispatch','push'):
            data = responses()
            data[4]['event'] = event
            with self.assertRaises(controller.UntrustedRequest):
                self.check(data)

    def test_fork_wrong_workflow_branch_revision_attempt_and_finished_run(self):
        for field, value in [('head_repository',dict(full_name='external/fork')),
            ('repository',dict(full_name='external/fork')),('path','.github/workflows/request-runner.yml'),
            ('head_branch','feature'),('head_sha','c'*40),('head_sha',''),('run_attempt',2),('status','completed')]:
            data = responses()
            data[4][field] = value
            with self.assertRaises(controller.UntrustedRequest):
                self.check(data)

    def test_unknown_body_fields_and_malformed_run_id_rejected(self):
        for body in ({}, {'run_id':True,'workload_sha':SHA}, {'run_id':'123','workload_sha':SHA},
            {'run_id':123,'workload_sha':SHA,'repository':'external/fork'}, {'run_id':123}):
            with self.assertRaises(controller.UntrustedRequest):
                self.check(body=body)

    def test_api_permission_failure_is_not_authorization(self):
        cloud = controller.Cloud(config())
        with patch.object(cloud, 'call', side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                cloud.validate_request(dict(run_id=123, workload_sha=SHA))

    def test_claim_run_uses_atomic_create_precondition(self):
        cloud = controller.Cloud(config())
        with patch.object(cloud, 'call', return_value={} ) as call:
            cloud.claim_run(123)
        self.assertIn('ifGenerationMatch=0', call.call_args.args[0])
        self.assertIn('runner%2Fdev%2Frequests%2F123.json', call.call_args.args[0])


class WorkflowOwnerPolicyTests(unittest.TestCase):
    def setUp(self):
        self.env = dict(GITHUB_REPOSITORY=owner_execution.REPOSITORY,GITHUB_REPOSITORY_OWNER='DimitryZH',
            GITHUB_ACTOR='DimitryZH',GITHUB_TRIGGERING_ACTOR='DimitryZH',GITHUB_EVENT_NAME='workflow_dispatch',
            GITHUB_REF='refs/heads/main',GITHUB_WORKFLOW_REF=owner_execution.WORKFLOW,
            GITHUB_SHA=TOOLING_SHA,GITHUB_WORKFLOW_SHA=TOOLING_SHA,GITHUB_RUN_ATTEMPT='1',GITHUB_RUN_ID='123')
        self.inputs = dict(workload_sha=SHA,reviewed=True)

    def test_prepare_preserves_explicit_source_sha_distinct_from_tooling_sha(self):
        result = owner_execution.prepare(self.env,self.inputs)
        self.assertEqual(result,dict(run_id=123,workload_sha=SHA))

    def test_owner_review_sha_and_injection_checks(self):
        for value in ('main','a'*39,'A'*40,'$(command)','a'*40+'\n'):
            with self.assertRaises(ValueError):
                owner_execution.prepare(self.env,self.inputs|{'workload_sha':value})
        for reviewed in (False,'true',None):
            with self.assertRaises(ValueError):
                owner_execution.prepare(self.env,self.inputs|{'reviewed':reviewed})

    def test_context_spoofing_and_retry_rejected_before_credentials(self):
        for key,value in [('GITHUB_ACTOR','external'),('GITHUB_TRIGGERING_ACTOR','external'),
            ('GITHUB_EVENT_NAME','pull_request_target'),('GITHUB_REF','refs/pull/1/merge'),
            ('GITHUB_RUN_ATTEMPT','2'),('GITHUB_WORKFLOW_SHA','c'*40),('GITHUB_REPOSITORY','external/fork')]:
            with self.assertRaises(ValueError):
                owner_execution.prepare(self.env|{key:value},self.inputs)

    def test_legacy_jobs_quarantined_and_smoke_contract_preserved(self):
        paths=list((ROOT/'.github/workflows').glob('*.yml'))
        self.assertEqual({p.name for p in paths},{'request-runner.yml','build-and-push.yml',
                                                'platform-smoke.yml','trail-supply.yml'})
        for p in paths:
            workflow=yaml.safe_load(p.read_text())
            if p.name in ('request-runner.yml', 'build-and-push.yml'):
                self.assertTrue(all(job.get('if')=='${{ false }}' for job in workflow['jobs'].values()))
                continue
            if p.name == 'trail-supply.yml':
                continue  # Covered by the frontend workflow harness.
            triggers=workflow.get('on',workflow.get(True))
            self.assertEqual(set(triggers),{'workflow_dispatch'})
            job=workflow['jobs']['smoke']
            self.assertEqual(job['needs'],'request')
            checkout=job['steps'][0]
            self.assertEqual(checkout['with']['repository'],owner_execution.REPOSITORY)
            self.assertEqual(checkout['with']['ref'],'${{ needs.request.outputs.workload_sha }}')
            self.assertFalse(checkout['with']['persist-credentials'])
            self.assertRegex(checkout['uses'],r'^actions/checkout@[0-9a-f]{40}$')
            self.assertEqual(workflow['permissions'],{'contents':'read'})
            self.assertFalse(any('artifact' in step.get('uses','') for j in workflow['jobs'].values() for step in j['steps']))


if __name__ == '__main__':
    unittest.main()
