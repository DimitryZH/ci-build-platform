"""Frontend trust boundaries, workflow wiring and registry identity; no live services."""
import copy
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

import yaml
from ci import trail_supply as trail
from ci import online_shop as producer
from test_owner_execution import controller, config, responses
from build_output_fixtures import image_archive

ROOT = Path(__file__).resolve().parents[1]


def environment():
    return dict(GITHUB_REPOSITORY='DimitryZH/ci-build-platform', GITHUB_REPOSITORY_OWNER='DimitryZH',
                GITHUB_ACTOR='DimitryZH', GITHUB_TRIGGERING_ACTOR='DimitryZH',
                GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_REF='refs/heads/main',
                GITHUB_WORKFLOW_REF=trail.WORKFLOW, GITHUB_RUN_ATTEMPT='1', GITHUB_RUN_ID='123',
                GITHUB_SHA='b' * 40, GITHUB_WORKFLOW_SHA='b' * 40)


def inputs():
    return dict(profile=trail.PROFILE['profile'], reviewed=True)


class FrontendPolicyTests(unittest.TestCase):
    def test_profile_and_controller_share_exact_reviewed_identity(self):
        self.assertEqual(trail.PROFILE, controller.TRAIL_PROFILE)
        self.assertEqual(trail.PROFILE_SHA256, controller.TRAIL_PROFILE_SHA256)
        self.assertEqual(trail.PROFILE['components'], ['frontend'])
        self.assertEqual(trail.PROFILE['destinations'],
                         {'frontend': 'docker.io/dmitryzhuravlev/trail-supply-frontend'})
        self.assertEqual(trail.PROFILE['sourceRevision'], 'e6a3be1aedebbca3573e7811bda8ceeb7f986c29')
        self.assertEqual(trail.PROFILE['handoffRevision'], 'b9f7f5ca943de284cc751441586aa8fb3a47fc99')

    def test_owner_and_inputs_fail_before_planner_or_credentials(self):
        self.assertEqual(trail.policy(environment(), inputs())['attempt'], 1)
        for changed in ({'profile': 'unknown'}, {'reviewed': False}, {'reviewed': 'true'},
                        {'repository': 'external/fork'}, {'components': 'frontend cartservice'},
                        {'source_revision': 'main'}, {'platform': 'linux/arm64'},
                        {'build_arguments': '["frontend.SOURCE_REVISION=other"]'}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                trail.policy(environment(), inputs() | changed)
        for key, value in [('GITHUB_ACTOR', 'external'), ('GITHUB_TRIGGERING_ACTOR', 'external'),
                           ('GITHUB_EVENT_NAME', 'workflow_run'), ('GITHUB_RUN_ATTEMPT', '2'),
                           ('GITHUB_WORKFLOW_REF', trail.WORKFLOW.replace('main', 'branch')),
                           ('GITHUB_SHA', 'c' * 40), ('GITHUB_REPOSITORY', 'external/fork')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                trail.policy(environment() | {key: value}, inputs())

    def test_controller_requires_independent_pin_and_exact_workflow(self):
        reference = trail.policy(environment(), inputs())
        body = trail.controller_request(reference)
        data = responses()
        data[4]['path'] = '.github/workflows/trail-supply.yml'
        cloud = controller.Cloud(config() | {'APPROVED_TRAIL_WORKFLOW_SHA': 'b' * 40})
        with patch.object(cloud, 'call', side_effect=data) as api:
            cloud.validate_request(body)
        self.assertEqual(api.call_count, 6)
        for changed in ({'profile': 'online-shop'}, {'profile_sha256': '0' * 64},
                        {'run_id': True}, {'request_version': 1}, {'request_version': 2.0}, {'source_revision': 'main'},
                        {'destination': 'docker.io/external/image'}):
            with self.subTest(changed=changed), patch.object(cloud, 'call') as api:
                with self.assertRaises(controller.UntrustedRequest):
                    cloud.validate_request(body | changed)
                api.assert_not_called()
        for pin in ('', 'main', 'A' * 40):
            disabled = controller.Cloud(config() | {'APPROVED_TRAIL_WORKFLOW_SHA': pin})
            with patch.object(disabled, 'call') as api, self.assertRaises(controller.UntrustedRequest):
                disabled.validate_request(body)
            api.assert_not_called()
        for index, field, value in [(4, 'path', '.github/workflows/platform-smoke.yml'),
                                     (4, 'run_attempt', 2), (4, 'actor', {'login': 'external'}),
                                     (4, 'head_repository', {'full_name': 'external/fork'}),
                                     (5, 'commit', {'sha': 'c' * 40})]:
            altered = copy.deepcopy(data)
            altered[index][field] = value
            with patch.object(cloud, 'call', side_effect=altered), self.assertRaises(controller.UntrustedRequest):
                cloud.validate_request(body)

    def test_gate_false_rejects_profile_without_cloud_calls(self):
        cloud = controller.Cloud(config())
        tf = unittest.mock.Mock()
        app = controller.create_app(config() | {'GITHUB_CONTROLLER_TOKEN': 'shared',
                                                'TRUSTED_WORKFLOWS_APPROVED': 'false'}, cloud, tf)
        with patch.object(cloud, 'validate_request') as validate:
            result = app.test_client().post('/run', headers={'X-Controller-Token': 'shared'},
                                           json=trail.controller_request(trail.policy(environment(), inputs())))
        self.assertEqual(result.status_code, 503)
        validate.assert_not_called()
        tf.provision.assert_not_called()

    def test_capacity_checks_smoke_and_all_chains_and_paginates(self):
        calls = []
        def runs(workflow, page):
            calls.append((workflow, page))
            if workflow == 'platform-smoke.yml':
                return [{'id': 1, 'status': 'completed'}] * 100 if page == 1 else []
            return []
        trail.capacity(123, runs)
        self.assertIn(('platform-smoke.yml', 2), calls)
        self.assertEqual({w for w, _ in calls},
                         {'platform-smoke.yml', 'trail-supply.yml', 'request-runner.yml', 'build-and-push.yml'})
        with self.assertRaises(ValueError):
            trail.capacity(123, lambda *_: [{'id': 5, 'status': 'in_progress'}])
        with self.assertRaises(OSError):
            trail.capacity(123, lambda *_: (_ for _ in ()).throw(OSError('API unavailable')))

    def test_tag_and_record_drift_fail_closed(self):
        with patch.object(producer, 'git', return_value=b'wrong\n'), self.assertRaisesRegex(ValueError, 'tag drift'):
            trail.source_metadata(Path('.'), fetch=False)
        with patch.object(producer, 'git', side_effect=[trail.PROFILE['sourceRevision'].encode(), b'{}']), \
                self.assertRaisesRegex(ValueError, 'record drift'):
            trail.source_metadata(Path('.'), fetch=False)


class FrontendExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.env = environment()
        self.reference = trail.policy(self.env, inputs())
        self.profile = copy.deepcopy(trail.PROFILE)
        workload = self.root / self.profile['workloadPath']
        workload.mkdir(parents=True)
        (workload / 'build.contract.json').write_bytes(b'contract')
        component = dict(id='frontend', sourcePath='src/frontend', buildContext='src/frontend',
                         dockerfile='src/frontend/Dockerfile', target=None, preparation=[],
                         buildArguments=dict(SOURCE_REVISION=self.profile['sourceRevision'], SKAFFOLD_GO_GCFLAGS=''))
        self.plan = dict(planVersion=1, contractVersion=1, repository=self.profile['repository'],
                         workloadPath=self.profile['workloadPath'], sourceRevision=self.profile['sourceRevision'],
                         toolingRevision=self.profile['sourceRevision'], platform='linux/amd64', components=[component])
        self.full = copy.deepcopy(self.plan)
        self.full['components'] += [dict(component, id='service' + str(i)) for i in range(10)]
        self.profile.update(contractSha256=producer.sha(b'contract'),
                            releaseRecordSha256=producer.sha(b'release'),
                            fullPlanSha256=producer.sha(producer.encoded(self.full)),
                            selectionPlanSha256=producer.sha(producer.encoded(self.plan)))
        for target, value in [('PROFILE', self.profile), ('PROFILE_SHA256', producer.sha(producer.encoded(self.profile)))]:
            p = patch.object(trail, target, value)
            p.start()
            self.addCleanup(p.stop)
        p = patch.object(trail, 'plans', return_value=(self.full, self.plan))
        p.start()
        self.addCleanup(p.stop)
        p = patch.object(trail, 'source_metadata', return_value={'sourceReleaseVersion': 1})
        p.start()
        self.addCleanup(p.stop)
        self.data = trail.envelope(self.root, self.reference)

    def test_artifact_identity_and_selection_are_recomputed(self):
        trail.validate(self.root, self.data, self.reference)
        for field, value in [('requestVersion', 1), ('profile', 'unknown'),
                             ('profileSha256', '0' * 64), ('planSha256', self.profile['fullPlanSha256']),
                             ('handoffRevision', 'c' * 40), ('destinations', {'frontend': 'external/image'}),
                             ('selection', dict(trail.selection(), components=['cartservice'])),
                             ('request', dict(self.reference, runId=999)), ('extra', True)]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                trail.validate(self.root, self.data | {field: value}, self.reference)
        with self.assertRaises(ValueError):
            trail.prepare_source(self.root, dict(trail.selection(), buildArguments=['frontend.X=y']))

    def test_request_and_runner_cli_correlate_exact_artifact_before_login(self):
        event = self.root / 'event.json'
        producer.write(event, {'inputs': {'profile': self.profile['profile'], 'reviewed': 'true'}})
        env = self.env | {'GITHUB_EVENT_PATH': str(event)}
        request = self.root / 'request'
        evidence = self.root / 'evidence'
        def invoke(*args):
            with patch.object(os, 'environ', env), patch('sys.argv', ['trail', *map(str, args)]), \
                    patch.object(producer, 'materialize') as materialize, \
                    patch.object(trail, 'release_bytes', return_value=b'release'):
                trail.main()
            return materialize
        materialize = invoke('request', '--source', self.root, '--output', request)
        self.assertEqual(materialize.call_args.args[1:],
                         (self.profile['sourceRevision'], self.profile['workloadPath']))
        self.assertEqual(json.loads((request / 'controller.json').read_bytes()), trail.controller_request(self.reference))
        invoke('validate', '--source', self.root, '--handoff', request / 'request.json', '--output', evidence)
        self.assertEqual(json.loads((evidence / 'request.json').read_bytes()), self.data)
        self.assertEqual(producer.sha((evidence / 'source-release.json').read_bytes()), self.profile['releaseRecordSha256'])
        altered = copy.deepcopy(self.data)
        altered['request']['runId'] = 999
        producer.write(request / 'request.json', altered)
        with patch.object(producer, 'publish') as publish, self.assertRaises(ValueError):
            invoke('build', '--source', self.root, '--handoff', request / 'request.json', '--output', evidence)
        publish.assert_not_called()
        self.assertTrue((evidence / 'failure.json').exists())
        self.assertFalse((evidence / 'publication-index.json').exists())

    def publication(self, fail=None, store="classic"):
        output = self.root / ('out-' + str(fail))
        output.mkdir()
        local = 'sha256:' + 'c' * 64
        digest = 'sha256:' + 'd' * 64
        image = dict(Id=local, Os='linux', Architecture='amd64',
                     Config=dict(Labels={'org.opencontainers.image.revision': self.profile['sourceRevision']}))
        config_bytes = b''
        export_digest = None
        calls = []
        class Registry:
            def __init__(self, repository):
                self.count = 0
            def config(self, reference):
                return config_bytes
            def manifest(self, reference):
                self.count += 1
                if fail == 'registry':
                    raise OSError('registry failure')
                if self.count == 1:
                    return (digest, {}) if fail == 'collision' else None
                if fail == 'digest' and self.count == 3:
                    return None
                return digest, dict(schemaVersion=2, mediaType='application/vnd.oci.image.manifest.v1+json', config=dict(
                    digest='sha256:' + 'e' * 64 if fail == 'config' else local))
        def execute(command, cwd=None):
            nonlocal local, config_bytes, export_digest
            calls.append(command)
            if command[1] == fail or (fail == 'build' and command[1] == 'buildx'):
                raise RuntimeError('operation failed')
            if command[1] == 'buildx':
                self.assertIn(self.profile['workloadPath'] + '/src/frontend', command)
                self.assertIn('SOURCE_REVISION=' + self.profile['sourceRevision'], command)
                archive = Path(command[command.index('--output') + 1].split('dest=', 1)[1])
                # The failing live metadata shape deliberately omits config.digest.
                local, fields = image_archive(archive, command[command.index('-t') + 1],
                                              self.profile['sourceRevision'], include_config=False)
                export_digest = fields['containerimage.digest']
                image['Id'] = local
                import tarfile
                with tarfile.open(archive) as tar:
                    config_bytes = tar.extractfile('blobs/sha256/' + local.split(':')[1]).read()
                config = json.loads(config_bytes)
                image['RootFS'] = dict(Type=config['rootfs']['type'], Layers=config['rootfs']['diff_ids'])
                if fail == 'metadata-config':
                    fields['containerimage.config.digest'] = 'sha256:' + '0' * 64
                if fail == 'metadata-manifest':
                    fields['containerimage.digest'] = 'sha256:' + '0' * 64
                producer.write(command[command.index('--metadata-file') + 1], fields)
            if command[1:3] == ['image', 'inspect']:
                observed = copy.deepcopy(image)
                if store == 'containerd':
                    observed['Id'] = digest if '@' in command[-1] else export_digest
                    observed['Descriptor'] = dict(digest=observed['Id'], mediaType='application/vnd.oci.image.manifest.v1+json')
                if '@' not in command[-1] and fail == 'loaded-config':
                    observed['Id'] = 'sha256:' + '0' * 64
                if '@' in command[-1] and fail == 'platform':
                    observed['Architecture'] = 'arm64'
                if '@' in command[-1] and fail == 'revision':
                    observed['Config']['Labels']['org.opencontainers.image.revision'] = 'wrong'
                return json.dumps([observed]).encode()
            return b''
        if fail:
            with self.assertRaises((ValueError, RuntimeError, OSError)):
                producer.publish(self.root, self.data, self.reference, output, execute, Registry, trail.prepare_source)
            self.assertTrue((output / 'failure.json').exists())
            self.assertFalse((output / 'frontend.result.json').exists())
            self.assertFalse((output / 'publication-index.json').exists())
            if fail in ('metadata-config', 'metadata-manifest', 'loaded-config', 'load'):
                self.assertFalse(any(c[1] == 'push' for c in calls))
            if fail in ('metadata-config', 'metadata-manifest'):
                self.assertFalse(any(c[1] == 'load' for c in calls))
        else:
            producer.write(output / 'plan.json', self.plan)
            producer.write(output / 'full-plan.json', self.full)
            (output / 'source-release.json').write_bytes(b'release')
            producer.publish(self.root, self.data, self.reference, output, execute, Registry, trail.prepare_source)
            trail.publication_index(output, self.data, self.reference)
            index = json.loads((output / 'publication-index.json').read_bytes())
            result = json.loads((output / 'frontend.result.json').read_bytes())
            self.assertFalse(index['complete'])
            self.assertEqual(index['status'], 'partial')
            self.assertEqual(len(index['expectedComponents']), 11)
            self.assertEqual(index['publishedComponents'], ['frontend'])
            self.assertEqual(index['candidateId'], 'trail-supply-1.0.0-candidate-123')
            self.assertEqual(result['buildResultVersion'], 1)
            self.assertEqual(result['image']['manifestDigest'], digest)
            self.assertEqual(result['image']['configDigest'], local)
            self.assertEqual(result['image']['localImageId'], export_digest if store == 'containerd' else local)
            self.assertEqual(result['image']['pulledImageId'], digest if store == 'containerd' else local)
            self.assertFalse(result['buildOutput']['metadataConfigDigestPresent'])
            self.assertEqual(result['buildOutput']['configDigest'], local)
            self.assertEqual('sha256:' + producer.sha((output / result['buildOutput']['configFile']).read_bytes()), local)
            self.assertEqual(result['image']['tag'], 'sha-' + self.profile['sourceRevision'] + '-q123a1-b123a1')
            self.assertEqual(index['results'][0]['sha256'], producer.sha((output / 'frontend.result.json').read_bytes()))
            for key in ('fullPlan', 'selectionPlan'):
                self.assertEqual(index[key]['sha256'], producer.sha((output / index[key]['path']).read_bytes()))
            self.assertTrue(any(c[1] == 'pull' and '@' + digest in c[-1] for c in calls))
        self.assertEqual(list(self.root.glob('build-export-*')), [])
        self.assertEqual(list(output.glob('*.tar')), [])
        return output

    def test_containerd_frontend_publication_keeps_distinct_identities(self):
        self.publication(store='containerd')

    def test_publication_verifies_image_and_writes_partial_index(self):
        self.publication()

    def test_failed_publication_never_emits_success(self):
        for failure in ('build', 'load', 'push', 'pull', 'registry', 'collision', 'digest', 'config',
                        'platform', 'revision', 'metadata-config', 'metadata-manifest', 'loaded-config'):
            with self.subTest(failure=failure):
                self.publication(failure)

    def test_index_requires_retained_files_with_exact_hashes(self):
        output = self.publication()
        (output / 'publication-index.json').unlink()
        (output / 'plan.json').write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'retained publication input hash mismatch'):
            trail.publication_index(output, self.data, self.reference)
        self.assertFalse((output / 'publication-index.json').exists())

    def test_workflow_runs_real_policy_before_artifacts_or_credentials(self):
        workflow = yaml.safe_load((ROOT / '.github/workflows/trail-supply.yml').read_text())
        smoke = yaml.safe_load((ROOT / '.github/workflows/platform-smoke.yml').read_text())
        self.assertEqual(workflow['concurrency'], smoke['concurrency'])
        self.assertFalse(workflow['concurrency']['cancel-in-progress'])
        self.assertEqual(set(workflow.get('on', workflow.get(True))), {'workflow_dispatch'})
        self.assertEqual(set(workflow['jobs']), {'request', 'build', 'measure'})
        for job_name in ('request', 'build'):
            job = workflow['jobs'][job_name]
            steps = job['steps']
            for step in steps:
                if 'uses' in step:
                    self.assertRegex(step['uses'], r'@[0-9a-f]{40}$')
            policy_step = steps[1]
            self.assertNotIn('if', policy_step)
            argv = shlex.split(policy_step['run'])[4:]
            self.assertEqual(argv, ['policy', '--phase', job_name])
            event_path = self.root / 'event.json'
            producer.write(event_path, {'inputs': {'profile': self.profile['profile'], 'reviewed': 'true'}})
            env = self.env | {'GITHUB_EVENT_PATH': str(event_path), 'GH_READ_TOKEN': 'fake'}
            for rerun in (False, True):
                with patch.object(os, 'environ', env | {'GITHUB_RUN_ATTEMPT': '2' if rerun else '1'}), \
                        patch('sys.argv', ['trail'] + argv), patch.object(producer, 'github_runs', return_value=[]) as api:
                    if rerun:
                        with self.assertRaises(ValueError):
                            trail.main()
                        api.assert_not_called()
                    else:
                        trail.main()
            for step in steps:
                if step.get('uses', '').startswith('actions/download-artifact@'):
                    self.assertEqual(step['with']['name'], 'trail-supply-request-${{ github.run_id }}-1')
            if job_name == 'build':
                self.assertIn("|| 'ubuntu-latest'", job['runs-on'])
                self.assertEqual(job['needs'], 'request')
                names = [s.get('uses', '').split('@')[0] for s in steps]
                validation = next(i for i, s in enumerate(steps) if 'trail_supply validate ' in s.get('run', ''))
                self.assertLess(validation, names.index('docker/login-action'))


class RegistryTransportTests(unittest.TestCase):
    def registry(self):
        response = unittest.mock.MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = b'{"token":"fake-pull-token"}'
        with patch.object(producer.urllib.request, 'urlopen', return_value=response):
            return producer.Registry(trail.PROFILE['destinations']['frontend'])

    def test_only_404_is_an_unused_tag(self):
        registry = self.registry()
        for status in (401, 403, 404, 429, 500):
            error = urllib.error.HTTPError('https://registry.invalid', status, 'failure', {}, None)
            with self.subTest(status=status), patch.object(producer.urllib.request, 'urlopen', side_effect=error):
                if status == 404:
                    self.assertIsNone(registry.manifest('new-tag'))
                else:
                    with self.assertRaises(urllib.error.HTTPError):
                        registry.manifest('new-tag')
        with patch.object(producer.urllib.request, 'urlopen', side_effect=TimeoutError), self.assertRaises(TimeoutError):
            registry.manifest('new-tag')

    def test_manifest_bytes_must_match_registry_digest_header(self):
        registry = self.registry()
        raw = b'{"schemaVersion":2,"config":{"digest":"sha256:config"}}'
        digest = 'sha256:' + producer.sha(raw)
        response = unittest.mock.MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = raw
        response.headers = {'Docker-Content-Digest': digest}
        with patch.object(producer.urllib.request, 'urlopen', return_value=response):
            self.assertEqual(registry.manifest('tag'), (digest, json.loads(raw)))
            response.headers = {'Docker-Content-Digest': 'sha256:' + '0' * 64}
            with self.assertRaisesRegex(ValueError, 'registry digest mismatch'):
                registry.manifest('tag')


@unittest.skipUnless(os.environ.get('TRAIL_SUPPLY_SOURCE'), 'Set TRAIL_SUPPLY_SOURCE to a pinned offline checkout')
class PinnedSourceTests(unittest.TestCase):
    def test_selected_source_tag_release_and_real_planner(self):
        root = Path(os.environ['TRAIL_SUPPLY_SOURCE'])
        full, plan = trail.plans(root)
        trail.source_metadata(root, fetch=False)
        self.assertEqual(len(full['components']), 11)
        self.assertEqual([c['id'] for c in plan['components']], ['frontend'])
        self.assertEqual(plan['components'][0]['buildArguments']['SKAFFOLD_GO_GCFLAGS'], '')

    def test_real_planner_rejects_reviewed_hash_or_contract_drift(self):
        root = Path(os.environ['TRAIL_SUPPLY_SOURCE'])
        for field, value in [('contractSha256', '0' * 64), ('fullPlanSha256', '0' * 64),
                             ('selectionPlanSha256', '0' * 64), ('contractVersion', 2)]:
            with self.subTest(field=field), patch.object(trail, 'PROFILE', trail.PROFILE | {field: value}), \
                    self.assertRaises(ValueError):
                trail.plans(root)


if __name__ == '__main__':
    unittest.main()
