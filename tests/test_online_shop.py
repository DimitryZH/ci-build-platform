import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ci import online_shop as ci
from build_output_fixtures import image_archive

REVISION = '87c39c498ebf4b7f9b7347f7b317aae27a0630f3'


class ProducerTests(unittest.TestCase):
    def setUp(self):
        self.inputs = dict(build_kind='online-shop', source_revision=REVISION,
                           components='frontend', platform='linux/amd64', build_arguments='[]')
        self.reference = dict(repository=ci.CI_REPOSITORY, runId=10, attempt=1,
                              toolingRevision='a' * 40, workflowRevision='a' * 40,
                              workflowRef=ci.CI_REPOSITORY + '/.github/workflows/request-runner.yml@refs/heads/main')
        self.event = dict(repository=dict(default_branch='main'), workflow_run=dict(
            repository=dict(full_name=ci.CI_REPOSITORY), head_repository=dict(full_name=ci.CI_REPOSITORY),
            event='workflow_dispatch', conclusion='success', path='.github/workflows/request-runner.yml',
            id=10, run_attempt=1, head_sha='a' * 40, head_branch='main'))
        self.data = dict(requestVersion=1, request=self.reference, selection=ci.selection(self.inputs))
        self.plan = dict(planVersion=1, contractVersion=1, repository=ci.REPOSITORY,
                         sourceRevision=REVISION, toolingRevision=REVISION, workloadPath=ci.WORKLOAD,
                         platform='linux/amd64', components=[dict(id='frontend', buildContext='src/frontend',
                         dockerfile='src/frontend/Dockerfile', target=None, preparation=[],
                         buildArguments=dict(SOURCE_REVISION=REVISION, SKAFFOLD_GO_GCFLAGS='all=-N -l'))])
        self.data.update(plan=self.plan, planSha256=ci.sha(ci.encoded(self.plan)),
                         destinations=dict(frontend='docker.io/dmitryzhuravlev/online-shop-frontend'),
                         contractSha256=ci.sha(b'contract'))

    def test_routes_and_invalid_inputs(self):
        self.assertEqual(ci.selection({})['kind'], 'sample')
        self.assertEqual(ci.selection(self.inputs)['components'], ['frontend'])
        for updates in [dict(source_revision='main'), dict(source_revision=REVISION.upper()),
                        dict(components=''), dict(components='frontend frontend'), dict(components='../frontend'),
                        dict(platform='linux/arm64'), dict(build_kind='other'),
                        dict(build_arguments='{}'), dict(build_arguments='[1]'),
                        dict(build_arguments='["frontend.X=x\\ny"]'),
                        dict(build_kind='sample')]:
            with self.subTest(updates=updates), self.assertRaises((ValueError, TypeError)):
                ci.selection(self.inputs | updates)

    def test_correlation_and_retries(self):
        self.assertEqual(ci.correlate(self.data, self.event)['kind'], 'online-shop')
        sample = ci.envelope({}, self.reference)
        self.assertEqual(ci.correlate(sample, self.event)['kind'], 'sample')
        for field, value in [('id', 11), ('run_attempt', 2), ('head_sha', 'b' * 40),
                             ('head_branch', 'feature'), ('event', 'push'), ('conclusion', 'failure'),
                             ('head_repository', dict(full_name='attacker/repo'))]:
            event = copy.deepcopy(self.event)
            event['workflow_run'][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                ci.correlate(self.data, event)
        with self.assertRaises(KeyError):
            ci.correlate({}, self.event)
        modified = copy.deepcopy(self.data)
        modified['plan']['platform'] = 'linux/arm64'
        with self.assertRaises(ValueError):
            ci.correlate(modified, self.event)

    def test_argument_array_and_target(self):
        c = self.plan['components'][0]
        command = ci.build_command(self.plan, c, 'example:tag', Path('metadata.json'), Path('image.tar'))
        self.assertIn('SKAFFOLD_GO_GCFLAGS=all=-N -l', command)
        self.assertNotIn('--target', command)
        c['target'] = 'final'
        command = ci.build_command(self.plan, c, 'tag', Path('metadata.json'), Path('image.tar'))
        self.assertEqual(command[command.index('--target') + 1], 'final')
        for path in ['../escape', '/abs', 'a/../b', 'C:/abs', 'a\\b']:
            with self.assertRaises(ValueError):
                ci.safe_path(path)

    def exercise_publication(self, fail=None, store="classic", defaults=False):
        image = dict(Id='sha256:' + 'c' * 64, Os='linux', Architecture='amd64',
                     Config=dict(Labels={'org.opencontainers.image.revision': REVISION}))
        config_bytes = b''
        exported_digest = None
        built_config = None
        calls = []
        class Registry:
            def __init__(self, repository):
                self.count = 0
            def config(self, reference):
                return b"changed config" if fail == "registry-config-bytes" else config_bytes
            def manifest(self, reference):
                self.count += 1
                if fail == 'registry':
                    raise OSError('unavailable')
                if self.count == 1:
                    return ('existing', {}) if fail == 'collision' else None
                if fail == 'missing':
                    return None
                if fail == 'index':
                    return 'sha256:' + 'd' * 64, dict(schemaVersion=2, manifests=[])
                config = 'sha256:' + 'e' * 64 if fail == 'published-config' else built_config
                return 'sha256:' + 'd' * 64, dict(schemaVersion=2, mediaType='application/vnd.oci.image.manifest.v1+json', config=dict(digest=config))
        def execute(command, cwd=None):
            nonlocal config_bytes, exported_digest, built_config
            calls.append(command)
            if command[1] == fail or (command[1:3] == ['buildx', 'build'] and fail == 'build'):
                raise RuntimeError('fake operation failure')
            if command[1:3] == ['buildx', 'build']:
                self.assertNotIn('--load', command)
                metadata = Path(command[command.index('--metadata-file') + 1])
                self.assertFalse(metadata.is_relative_to(Path(cwd).resolve() / ci.WORKLOAD))
                archive = Path(command[command.index('--output') + 1].split('dest=', 1)[1])
                image['Id'], fields = image_archive(archive, command[command.index('-t') + 1], REVISION)
                import tarfile
                with tarfile.open(archive) as tar:
                    config_bytes = tar.extractfile('blobs/sha256/' + image['Id'].split(':')[1]).read()
                built_config = image['Id']
                exported_digest = fields['containerimage.digest']
                config = json.loads(config_bytes)
                image['RootFS'] = dict(Type=config['rootfs']['type'], Layers=config['rootfs']['diff_ids'])
                if fail == 'invalid-build-config':
                    fields['containerimage.config.digest'] = 'invalid'
                ci.write(metadata, fields)
            if command[1:3] == ['image', 'inspect']:
                result = copy.deepcopy(image)
                if defaults:
                    result['Config'].update(Cmd=None, OnBuild=None, User='', Volumes=None)
                if '@' not in command[-1] and fail == 'loaded-default':
                    result['Config']['User'] = 'changed'
                if store == 'containerd':
                    result['Id'] = 'sha256:' + 'd' * 64 if '@' in command[-1] else exported_digest
                    result['Descriptor'] = dict(digest=result['Id'], mediaType='application/vnd.oci.image.manifest.v1+json')
                if '@' not in command[-1] and fail == 'loaded-config':
                    result['Id'] = 'sha256:' + 'f' * 64
                if '@' in command[-1] and fail in ('retrieved-config', 'published-config'):
                    result['Id'] = 'sha256:' + 'e' * 64
                if '@' in command[-1] and fail == 'label':
                    result['Config']['Labels']['org.opencontainers.image.revision'] = 'wrong'
                if '@' in command[-1] and fail == 'platform':
                    result['Architecture'] = 'arm64'
                return json.dumps([result]).encode()
            return b''
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            root = Path(directory)
            (root / ci.WORKLOAD).mkdir(parents=True)
            (root / ci.WORKLOAD / 'build.contract.json').write_bytes(b'contract')
            output = root / 'output'
            output.mkdir()
            with patch.object(ci, 'prepare', return_value=(self.plan, self.data['destinations'])):
                if fail:
                    with self.assertRaises((ValueError, RuntimeError, OSError)):
                        ci.publish(root, self.data, self.reference | dict(runId=20), output, execute, Registry)
                    self.assertEqual(list(output.glob('*.result.json')), [])
                    diagnostic = json.loads((output / 'failure.json').read_bytes())
                    self.assertEqual(diagnostic['status'], 'failed')
                    self.assertTrue(diagnostic['diagnostic'])
                    if fail == 'published-config':
                        self.assertIn('published manifest config', diagnostic['diagnostic'])
                    if fail == 'retrieved-config':
                        self.assertIn('inspected image ID', diagnostic['diagnostic'])
                    if fail == 'loaded-default':
                        self.assertFalse(any(c[1] == 'push' for c in calls))
                else:
                    ci.publish(root, self.data, self.reference | dict(runId=20), output, execute, Registry)
                    result = json.loads((output / 'frontend.result.json').read_bytes())
                    self.assertEqual(result['buildResultVersion'], 1)
                    self.assertIn('q10a1-b20a1', result['image']['tag'])
                    self.assertEqual(result['image']['manifestDigest'], 'sha256:' + 'd' * 64)
                    self.assertEqual(result['image']['localImageId'], exported_digest if store == 'containerd' else built_config)
                    self.assertEqual(result['image']['pulledImageId'], 'sha256:' + 'd' * 64 if store == 'containerd' else built_config)
                    self.assertIsNone(result['image']['indexDigest'])
                    self.assertEqual(result['image']['configDigest'], built_config)
                    buildx = json.loads((output / 'frontend.buildx.json').read_bytes())
                    self.assertEqual(result['image']['configDigest'], buildx['containerimage.config.digest'])
                    self.assertEqual(result['sourceRevision'], REVISION)
                    self.assertEqual(result['build']['toolingRevision'], 'a' * 40)
                    self.assertTrue(any(c[1] == 'pull' and '@sha256:' in c[-1] for c in calls))

    def test_containerd_load_and_pull_manifest_ids(self):
        self.exercise_publication(store='containerd')

    def test_defaults_survive_load_and_immutable_pull_in_both_stores(self):
        for store in ('classic', 'containerd'):
            with self.subTest(store=store):
                self.exercise_publication(store=store, defaults=True)

    def test_nondefault_user_after_load_stops_before_push(self):
        self.exercise_publication(fail='loaded-default', defaults=True)

    def test_successful_metadata(self):
        self.exercise_publication()

    def test_failures_never_emit_success(self):
        for failure in ['build', 'push', 'pull', 'registry', 'collision', 'missing', 'index', 'label', 'platform']:
            with self.subTest(failure=failure):
                self.exercise_publication(failure)

    def test_publication_must_match_actual_build(self):
        for failure in ['published-config', 'retrieved-config', 'loaded-config', 'invalid-build-config', 'registry-config-bytes']:
            with self.subTest(failure=failure):
                self.exercise_publication(failure)

    def test_source_bytes_and_hidden_artifacts(self):
        # Keep temporary Git metadata outside workspace file watchers on Windows.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ci.run(['git', 'init', str(root)])
            ci.git(root, 'config', 'core.autocrlf', 'false')
            (root / ci.WORKLOAD).mkdir(parents=True)
            source = root / ci.WORKLOAD / 'source.txt'
            source.write_bytes(b'hello\n')
            ci.git(root, 'add', '.')
            ci.git(root, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-m', 'test: source')
            revision = ci.git(root, 'rev-parse', 'HEAD').decode().strip()
            ci.verify_checkout(root, revision)
            source.write_bytes(b'hello\r\n')
            with self.assertRaises(ValueError):
                ci.verify_checkout(root, revision)
            source.write_bytes(b'hello\n')
            (root / ci.WORKLOAD / 'extra').write_bytes(b'undeclared')
            with self.assertRaises(ValueError):
                ci.verify_checkout(root, revision)

    def test_plan_consumption_and_hash_rejection(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            root = Path(directory)
            workload = root / ci.WORKLOAD
            (workload / 'src/frontend').mkdir(parents=True)
            dockerfile = workload / 'src/frontend/Dockerfile'
            dockerfile.write_bytes(b'FROM scratch\n')
            component = self.plan['components'][0]
            component.update(inputs=[dict(path=component['dockerfile'], sha256=ci.sha(dockerfile.read_bytes()))],
                             dockerfileSha256=ci.sha(dockerfile.read_bytes()))
            ci.write(workload / 'fake-plan.json', self.plan)
            (workload / 'build_plan.py').write_text(
                'import json\nfrom pathlib import Path\n'
                'def plan(root, *args):\n'
                '    return json.loads((Path(root) / "workloads/online-shop/fake-plan.json").read_bytes())\n')
            ci.write(workload / 'images.lock.json', dict(components=[dict(id='frontend', sourcePath='src/frontend',
                     image=dict(repository=self.data['destinations']['frontend']))]))
            with patch.object(ci, 'verify_checkout'):
                plan, destinations = ci.prepare(root, self.data['selection'])
                self.assertEqual(plan, self.plan)
                self.assertEqual(destinations, self.data['destinations'])
                dockerfile.write_bytes(b'FROM malicious\n')
                with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                    ci.prepare(root, self.data['selection'])
                dockerfile.write_bytes(b'FROM scratch\n')
                ci.write(workload / 'images.lock.json', dict(components=[dict(id='frontend', sourcePath='src/frontend',
                         image=dict(repository='docker.io/other/online-shop-frontend'))]))
                with self.assertRaisesRegex(ValueError, 'namespace'):
                    ci.prepare(root, self.data['selection'])


if __name__ == '__main__':
    unittest.main()
