"""Synthetic publication records only; no image build/push or infrastructure."""
import copy
import json
import os
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from ci import trail_supply as trail, trail_index, online_shop as producer, build_output
from build_output_fixtures import image_archive
from test_trail_supply import environment
from test_owner_execution import controller, config, responses

ROOT = Path(__file__).resolve().parents[1]
ACCEPTED = ROOT / 'docs/evidence/issue-3/50694286565-1'


def reference(run):
    sha = ('b' if run % 2 else 'c') * 40
    return producer.identity(environment() | {'GITHUB_RUN_ID': str(run), 'GITHUB_SHA': sha, 'GITHUB_WORKFLOW_SHA': sha})


class ComponentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.full = json.loads((ACCEPTED / 'full-plan.json').read_bytes())
        self.ids = [c['id'] for c in self.full['components']]
        self.assertEqual(producer.sha((ACCEPTED / 'full-plan.json').read_bytes()), trail.PROFILE['fullPlanSha256'])

    def data(self, ids, run):
        plan = self.full | {'components': [c for c in self.full['components'] if c['id'] in ids]}
        return dict(profile=trail.COMPONENT_PROFILE['profile'], profileSha256=trail.COMPONENT_PROFILE_SHA256,
                    selection=trail.selection(sorted(ids)), plan=plan, planSha256=producer.sha(producer.encoded(plan)),
                    fullPlan=self.full, contractSha256=trail.PROFILE['contractSha256'],
                    destinations=trail.destinations(ids), request=reference(run))

    def bundle(self, ids, run, missing=(), failed=False):
        output = self.root / ('run-' + str(run))
        output.mkdir()
        data = self.data(ids, run)
        producer.write(output / 'plan.json', data['plan'])
        (output / 'full-plan.json').write_bytes((ACCEPTED / 'full-plan.json').read_bytes())
        (output / 'source-release.json').write_bytes((ACCEPTED / 'source-release.json').read_bytes())
        template = json.loads((ACCEPTED / 'frontend.result.json').read_bytes())
        for c in data['plan']['components']:
            if c['id'] in missing:
                continue
            result = copy.deepcopy(template)
            tag = f"sha-{trail.PROFILE['sourceRevision']}-q{run}a1-b{run}a1"
            archive = self.root / 'synthetic.tar'
            config_digest, metadata = image_archive(archive, data['destinations'][c['id']] + ':' + tag,
                                                   trail.PROFILE['sourceRevision'])
            exported = build_output.verify(archive, metadata, data['destinations'][c['id']] + ':' + tag,
                                            'linux/amd64', trail.PROFILE['sourceRevision'], output, c['id'])
            archive.unlink()
            raw = (output / exported['manifestFile']).read_bytes()
            name = c['id'] + '.registry-manifest.json'
            (output / name).write_bytes(raw)
            result.update(componentId=c['id'], buildContext=c['buildContext'], dockerfile=c['dockerfile'],
                          target=c['target'], effectiveArguments=c['buildArguments'],
                          planSha256=data['planSha256'], request=data['request'], build=data['request'],
                          profile=data['profile'], buildOutput=exported,
                          registryManifest=dict(path=name, sha256=producer.sha(raw)),
                          image=dict(repository=data['destinations'][c['id']], tag=tag,
                                     manifestDigest=exported['manifestDigest'], configDigest=config_digest,
                                     localImageId=exported['manifestDigest'], pulledImageId=exported['manifestDigest'],
                                     indexDigest=None))
            producer.write(output / (c['id'] + '.result.json'), result)
        trail_index.dispatch_index(output, data, data['request'], failed)
        return output

    def rewrite_result(self, bundle, change):
        index = json.loads((bundle / 'publication-index.json').read_bytes())
        record = index['results'][0]
        result = json.loads((bundle / record['path']).read_bytes())
        change(result)
        producer.write(bundle / record['path'], result)
        record['sha256'] = producer.sha((bundle / record['path']).read_bytes())
        record['image'] = result['image']
        index['publicationSetIdentity'] = trail_index.set_basis(index['results'])
        index['publicationSetId'] = trail_index.set_identity(index['results'])
        producer.write(bundle / 'publication-index.json', index)

    def test_explicit_policy_destinations_and_fixed_frontend_compatibility(self):
        for ids in (['adservice'], ['shippingservice', 'cartservice'], self.ids):
            payload = dict(profile=trail.COMPONENT_PROFILE['profile'], components=' '.join(ids), reviewed=True)
            self.assertEqual(trail.policy(environment(), payload)['attempt'], 1)
            self.assertEqual(trail.reviewed_selection(payload)[1], sorted(ids))
        for change in ({'components': ''}, {'components': 'frontend frontend'}, {'components': '../frontend'},
                       {'profile': 'unknown'}, {'destination': 'docker.io/other/image'}, {'reviewed': False}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                trail.policy(environment(), dict(profile=trail.COMPONENT_PROFILE['profile'], components='frontend', reviewed=True) | change)
        for c in self.ids:
            self.assertEqual(trail.destinations([c])[c], 'docker.io/dmitryzhuravlev/trail-supply-' + c)
        with patch.object(trail, 'COMPONENT_PROFILE', trail.COMPONENT_PROFILE | {'destinationPrefix': 'docker.io/other/'}):
            with self.assertRaises(ValueError):
                trail.destinations(['frontend'])
        self.assertNotIn('redis', self.ids)
        self.assertEqual(trail.reviewed_selection(dict(profile=trail.PROFILE['profile'], reviewed=True, components=''))[1], ['frontend'])

    def test_controller_accepts_only_its_bundled_components_profile(self):
        body = trail.controller_request(reference(123), trail.COMPONENT_PROFILE)
        self.assertEqual(controller.TRAIL_PROFILES[body['profile']], body['profile_sha256'])
        cloud = controller.Cloud(config() | {'APPROVED_TRAIL_WORKFLOW_SHA': 'b' * 40})
        data = responses()
        data[4]['path'] = '.github/workflows/trail-supply.yml'
        with patch.object(cloud, 'call', side_effect=data):
            cloud.validate_request(body)
        for change in ({'profile_sha256': '0' * 64}, {'components': ['frontend']}, {'profile': 'unknown'}):
            with patch.object(cloud, 'call') as api, self.assertRaises(controller.UntrustedRequest):
                cloud.validate_request(body | change)
            api.assert_not_called()

    def test_legacy_frontend_bundle_is_accepted_without_rewriting_result(self):
        checked = trail_index.verify_bundle(ACCEPTED)
        self.assertEqual(len(checked['entries']), 1)
        output = self.root / 'legacy-set'
        index = trail_index.aggregate([ACCEPTED], output)
        self.assertFalse(index['complete'])
        self.assertNotIn('build', index)
        self.assertEqual((output / index['results'][0]['path']).read_bytes(), (ACCEPTED / 'frontend.result.json').read_bytes())

    def test_multirun_complete_set_preserves_each_producing_run_and_retained_paths(self):
        bundles = [self.bundle([c], 1000 + i) for i, c in enumerate(self.ids)]
        a = trail_index.aggregate(bundles, self.root / 'complete', require_complete=True)
        b = trail_index.aggregate(list(reversed(bundles)), self.root / 'reordered', require_complete=True)
        self.assertTrue(a['complete'])
        self.assertEqual(a['publishedComponents'], self.ids)
        self.assertEqual(a['publicationSetId'], b['publicationSetId'])
        self.assertTrue(a['publicationSetId'].endswith(producer.sha(producer.encoded(a['publicationSetIdentity']))))
        self.assertNotIn('request', a)
        self.assertNotIn('build', a)
        self.assertEqual(len({r['build']['runId'] for r in a['results']}), 11)
        self.assertEqual(len({r['build']['toolingRevision'] for r in a['results']}), 2)
        for r in a['results']:
            self.assertEqual(producer.sha((self.root / 'complete' / r['path']).read_bytes()), r['sha256'])
            self.assertEqual(producer.sha((self.root / 'complete' / r['selectionPlan']['path']).read_bytes()), r['selectionPlan']['sha256'])

    def test_partial_set_requires_explicit_complete_gate_and_rejects_duplicate_results(self):
        bundle = self.bundle(['adservice'], 2001)
        index = trail_index.aggregate([bundle], self.root / 'partial')
        self.assertFalse(index['complete'])
        self.assertEqual(len(index['missingComponents']), 10)
        for bundles, complete in [([bundle], True), ([bundle, bundle], False),
                                  ([ACCEPTED, self.bundle(['frontend'], 2002)], False)]:
            with self.subTest(complete=complete), self.assertRaises(ValueError):
                trail_index.aggregate(bundles, self.root / 'reject', complete)
            self.assertFalse((self.root / 'reject').exists())

    def test_missing_duplicate_mismatched_or_unverified_results_fail_closed(self):
        changes = [lambda r: r.update(sourceRevision='0' * 40),
                   lambda r: r['build'].update(attempt=2),
                   lambda r: r['image'].update(repository='docker.io/other/image'),
                   lambda r: r['image'].update(configDigest='sha256:' + '0' * 64),
                   lambda r: r['image'].update(manifestDigest='sha256:' + '0' * 64),
                   lambda r: r.update(planSha256='0' * 64),
                   lambda r: r.update(status='failed'),
                   lambda r: r.update(effectiveArguments={}),
                   lambda r: r['image'].update(localImageId='sha256:' + '0' * 64)]
        for i, change in enumerate(changes):
            bundle = self.bundle(['cartservice'], 3000 + i)
            self.rewrite_result(bundle, change)
            with self.subTest(i=i), self.assertRaises(ValueError):
                trail_index.aggregate([bundle], self.root / ('bad-' + str(i)))
        bundle = self.bundle(['adservice'], 3100)
        (bundle / 'adservice.result.json').unlink()
        with self.assertRaises(ValueError):
            trail_index.aggregate([bundle], self.root / 'missing')

    def test_bad_index_hash_membership_and_traversal_are_rejected(self):
        for i, change in enumerate([
            lambda v: v.update(complete=True),
            lambda v: v['results'].append(copy.deepcopy(v['results'][0])),
            lambda v: v['results'][0].update(path='../other.json'),
            lambda v: v['selectionPlan'].update(sha256='0' * 64),
            lambda v: v.update(expectedComponents=['frontend']),
            lambda v: v.update(sourceRepository='https://example.invalid'),
        ]):
            bundle = self.bundle(['adservice'], 4000 + i)
            index = json.loads((bundle / 'publication-index.json').read_bytes())
            change(index)
            producer.write(bundle / 'publication-index.json', index)
            with self.subTest(i=i), self.assertRaises(ValueError):
                trail_index.verify_bundle(bundle)

    def test_failed_batch_retains_successes_as_partial_and_missing_success_is_rejected(self):
        bundle = self.bundle(['adservice', 'cartservice'], 5000, missing=['cartservice'], failed=True)
        checked = trail_index.verify_bundle(bundle)
        self.assertEqual([r['componentId'] for r in checked['entries']], ['adservice'])
        index = trail_index.aggregate([bundle], self.root / 'failed-batch-set')
        self.assertFalse(index['complete'])
        self.assertEqual(index['bundles'][0]['producerOutcome'], 'failed')
        with self.assertRaises(ValueError):
            self.bundle(['adservice', 'cartservice'], 5001, missing=['cartservice'], failed=False)


    @unittest.skipUnless(os.environ.get('TRAIL_SUPPLY_SOURCE'), 'Set TRAIL_SUPPLY_SOURCE to pinned offline checkout')
    def test_authoritative_contract_selection_and_no_redis(self):
        source = Path(os.environ['TRAIL_SUPPLY_SOURCE'])
        contract = json.loads((source / trail.PROFILE['workloadPath'] / 'build.contract.json').read_bytes())
        self.assertEqual(self.ids, [c['id'] for c in contract['components']])
        for ids in ([c] for c in self.ids):
            _, selected = trail.plans(source, ids)
            self.assertEqual([c['id'] for c in selected['components']], ids)
        for ids in (['redis'], ['unknown'], [], ['frontend', 'frontend']):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                trail.plans(source, ids)

    @unittest.skipUnless(os.environ.get('TRAIL_SUPPLY_SOURCE'), 'Set TRAIL_SUPPLY_SOURCE to pinned offline checkout')
    def test_producer_is_sequential_and_stops_on_first_component_failure(self):
        source = Path(os.environ['TRAIL_SUPPLY_SOURCE'])
        work = self.root / trail.PROFILE['workloadPath']
        work.mkdir(parents=True)
        (work / 'build.contract.json').write_bytes((source / trail.PROFILE['workloadPath'] / 'build.contract.json').read_bytes())
        data = self.data(['adservice', 'cartservice', 'checkoutservice'], 6000)
        output = self.root / 'executed'
        output.mkdir()
        for name, value in [('plan.json', data['plan']), ('full-plan.json', self.full)]:
            producer.write(output / name, value)
        (output / 'source-release.json').write_bytes((ACCEPTED / 'source-release.json').read_bytes())
        images, built = {}, []

        class Registry:
            def __init__(self, repository):
                self.repository, self.count, self.raw_manifests = repository, 0, {}
            def manifest(self, reference):
                self.count += 1
                if self.count == 1:
                    return None
                state = images[self.repository]
                self.raw_manifests[state['digest']] = state['manifest']
                return state['digest'], json.loads(state['manifest'])
            def config(self, digest):
                return images[self.repository]['config']

        def execute(command, cwd=None):
            if command[1:3] == ['buildx', 'build']:
                tag = command[command.index('-t') + 1]
                repository = tag.split(':')[0]
                built.append(repository)
                if repository.endswith('cartservice'):
                    raise RuntimeError('offline simulated build failure')
                archive = Path(command[command.index('--output') + 1].split('dest=', 1)[1])
                config_digest, fields = image_archive(archive, tag, trail.PROFILE['sourceRevision'])
                with tarfile.open(archive) as tar:
                    config_raw = tar.extractfile('blobs/sha256/' + config_digest.split(':')[1]).read()
                    manifest = tar.extractfile('blobs/sha256/' + fields['containerimage.digest'].split(':')[1]).read()
                images[repository] = dict(config=config_raw, manifest=manifest, digest=fields['containerimage.digest'])
                producer.write(Path(command[command.index('--metadata-file') + 1]), fields)
            if command[1:3] == ['image', 'inspect']:
                repository = command[-1].split('@')[0].split(':')[0]
                state = images[repository]
                c = json.loads(state['config'])
                return json.dumps([dict(Id=state['digest'], Descriptor=dict(digest=state['digest'],
                    mediaType='application/vnd.oci.image.manifest.v1+json'), Os=c['os'], Architecture=c['architecture'],
                    Config=c['config'], RootFS=dict(Type=c['rootfs']['type'], Layers=c['rootfs']['diff_ids']))]).encode()
            return b''

        with self.assertRaises(RuntimeError):
            producer.publish(self.root, data, data['request'], output, execute, Registry,
                             lambda *_: (data['plan'], data['destinations']))
        self.assertEqual(built, [trail.destinations(['adservice'])['adservice'], trail.destinations(['cartservice'])['cartservice']])
        self.assertTrue((output / 'adservice.result.json').exists())
        self.assertTrue((output / 'cartservice.failure.json').exists())
        self.assertFalse((output / 'checkoutservice.result.json').exists())
        trail_index.dispatch_index(output, data, data['request'], failed=True)
        checked = trail_index.verify_bundle(output)
        self.assertEqual([e['componentId'] for e in checked['entries']], ['adservice'])
        self.assertEqual(checked['index']['failures'][0]['componentId'], 'cartservice')


    def test_gate_false_rejects_components_profile_before_cloud_or_terraform(self):
        cloud, tf = controller.Cloud(config()), unittest.mock.Mock()
        app = controller.create_app(config() | {'GITHUB_CONTROLLER_TOKEN': 'shared',
                                                'TRUSTED_WORKFLOWS_APPROVED': 'false'}, cloud, tf)
        with patch.object(cloud, 'validate_request') as validate:
            response = app.test_client().post('/run', headers={'X-Controller-Token': 'shared'},
                json=trail.controller_request(reference(123), trail.COMPONENT_PROFILE))
        self.assertEqual(response.status_code, 503)
        validate.assert_not_called()
        tf.provision.assert_not_called()

    @unittest.skipUnless(os.environ.get('TRAIL_SUPPLY_SOURCE'), 'Set TRAIL_SUPPLY_SOURCE to pinned offline checkout')
    def test_new_request_and_validate_bind_real_plan_to_dispatched_selection(self):
        import sys
        source = Path(os.environ['TRAIL_SUPPLY_SOURCE'])
        event = self.root / 'event.json'
        payload = dict(profile=trail.COMPONENT_PROFILE['profile'], components='shippingservice cartservice', reviewed=True)
        producer.write(event, {'inputs': payload})
        env = environment() | {'GITHUB_EVENT_PATH': str(event)}
        metadata = trail.source_metadata
        request, validated = self.root / 'request', self.root / 'validated'
        def invoke(operation, output, handoff=None):
            argv = ['trail', operation, '--source', str(source), '--output', str(output)]
            if handoff:
                argv += ['--handoff', str(handoff)]
            with patch.object(sys, 'argv', argv), patch.object(trail.os, 'environ', env), \
                    patch.object(producer, 'materialize'), \
                    patch.object(trail, 'source_metadata', side_effect=lambda r, fetch=True: metadata(r, fetch=False)):
                trail.main()
        invoke('request', request)
        data = json.loads((request / 'request.json').read_bytes())
        self.assertEqual(data['requestVersion'], 3)
        self.assertEqual(data['selection']['components'], ['cartservice', 'shippingservice'])
        self.assertEqual(json.loads((request / 'controller.json').read_bytes())['profile'], trail.COMPONENT_PROFILE['profile'])
        invoke('validate', validated, request / 'request.json')
        self.assertEqual(json.loads((validated / 'plan.json').read_bytes()), data['plan'])
        producer.write(event, {'inputs': payload | {'components': 'adservice'}})
        with self.assertRaisesRegex(ValueError, 'dispatched selection'):
            invoke('validate', validated, request / 'request.json')
        producer.write(event, {'inputs': payload | {'components': 'redis'}})
        invalid = self.root / 'invalid'
        with self.assertRaisesRegex(ValueError, 'pinned contract'):
            invoke('request', invalid)
        self.assertFalse((invalid / 'controller.json').exists())
