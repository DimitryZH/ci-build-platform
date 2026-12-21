"""Offline regression from run 50386972197; no Docker or registry calls."""
import copy
import hashlib
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from ci import build_output, online_shop

OBSERVED = json.loads((Path(__file__).parent / 'fixtures/docker-containerd-identity.json').read_bytes())
ADSERVICE = json.loads((Path(__file__).parent / 'fixtures/docker-inspect-adservice-defaults.json').read_bytes())


class ImageIdentityTests(unittest.TestCase):
    def verify(self, image):
        return build_output.inspect_identity(image, OBSERVED['manifestDigest'],
            json.loads(OBSERVED['manifestRaw']), OBSERVED['configDigest'], json.loads(OBSERVED['configRaw']))

    def test_observed_manifest_id_and_classic_config_id(self):
        for raw, key in [('manifestRaw', 'manifestDigest'), ('configRaw', 'configDigest')]:
            self.assertEqual('sha256:' + hashlib.sha256(OBSERVED[raw].encode()).hexdigest(), OBSERVED[key])
        self.assertNotEqual(OBSERVED['manifestDigest'], OBSERVED['configDigest'])
        self.assertEqual(self.verify(OBSERVED['inspect']), OBSERVED['manifestDigest'])
        classic = copy.deepcopy(OBSERVED['inspect'])
        classic['Id'] = OBSERVED['configDigest']
        del classic['Descriptor']
        self.assertEqual(self.verify(classic), OBSERVED['configDigest'])

    def test_unknown_ids_descriptors_indexes_and_changed_content_fail_closed(self):
        mutations = [
            lambda i: i.update(Id='sha256:' + '0' * 64),
            lambda i: i.update(Id='invalid'),
            lambda i: i.pop('Descriptor'),
            lambda i: i['Descriptor'].update(digest=OBSERVED['configDigest']),
            lambda i: i['Descriptor'].update(mediaType='application/vnd.oci.image.index.v1+json'),
            lambda i: i.update(Architecture='arm64'),
            lambda i: i['Config']['Labels'].update({'org.opencontainers.image.revision': 'wrong'}),
            lambda i: i['Config'].update(Entrypoint=['/other']),
            lambda i: i['RootFS']['Layers'].reverse(),
            lambda i: i['RootFS']['Layers'].pop(),
            lambda i: i['RootFS']['Layers'].append('sha256:' + '0' * 64),
        ]
        for number, mutate in enumerate(mutations):
            with self.subTest(number=number):
                image = copy.deepcopy(OBSERVED['inspect'])
                mutate(image)
                with self.assertRaises(ValueError):
                    self.verify(image)

    def test_registry_config_raw_hash_is_mandatory(self):
        registry = object.__new__(online_shop.Registry)
        registry.name, registry.token = 'example/frontend', 'offline-placeholder'
        for raw, accepted in [(OBSERVED['configRaw'].encode(), True), (b'changed', False)]:
            with self.subTest(accepted=accepted), patch.object(online_shop.urllib.request, 'urlopen',
                                                              return_value=io.BytesIO(raw)):
                if accepted:
                    self.assertEqual(registry.config(OBSERVED['configDigest']), raw)
                else:
                    with self.assertRaisesRegex(ValueError, 'config blob hash'):
                        registry.config(OBSERVED['configDigest'])


class DockerDefaultFieldsTests(unittest.TestCase):
    def verify(self, image, config=None):
        return build_output.inspect_identity(image, ADSERVICE['manifestDigest'],
            json.loads(ADSERVICE['manifestRaw']), ADSERVICE['configDigest'],
            json.loads(ADSERVICE['configRaw']) if config is None else config)

    def test_observed_raw_hashes_and_both_image_stores(self):
        original = copy.deepcopy(ADSERVICE)
        for raw, key in [('manifestRaw', 'manifestDigest'), ('configRaw', 'configDigest')]:
            self.assertEqual('sha256:' + hashlib.sha256(ADSERVICE[raw].encode()).hexdigest(), ADSERVICE[key])
        manifest = json.loads(ADSERVICE['manifestRaw'])
        self.assertEqual(manifest['config']['digest'], ADSERVICE['configDigest'])
        self.assertEqual(manifest['config']['size'], len(ADSERVICE['configRaw'].encode()))
        config = json.loads(ADSERVICE['configRaw'])
        self.assertEqual(config['config']['Labels']['org.opencontainers.image.revision'],
                         'e6a3be1aedebbca3573e7811bda8ceeb7f986c29')
        self.assertEqual(self.verify(ADSERVICE['inspect']), ADSERVICE['configDigest'])
        containerd = copy.deepcopy(ADSERVICE['inspect'])
        containerd['Id'] = ADSERVICE['manifestDigest']
        containerd['Descriptor'] = dict(digest=ADSERVICE['manifestDigest'], mediaType=manifest['mediaType'])
        self.assertEqual(self.verify(containerd), ADSERVICE['manifestDigest'])
        self.assertEqual(ADSERVICE, original, 'comparison must not rewrite retained evidence')

    def test_any_subset_of_only_observed_added_defaults(self):
        exported = json.loads(ADSERVICE['configRaw'])['config']
        defaults = {'Cmd': None, 'OnBuild': None, 'User': '', 'Volumes': None}
        for mask in range(16):
            with self.subTest(mask=mask):
                image = copy.deepcopy(ADSERVICE['inspect'])
                image['Config'] = copy.deepcopy(exported)
                for number, (key, default) in enumerate(defaults.items()):
                    self.assertNotIn(key, exported)
                    if mask & (1 << number):
                        image['Config'][key] = default
                self.assertEqual(self.verify(image), ADSERVICE['configDigest'])

    def test_nondefault_and_other_empty_representations_are_rejected(self):
        rejected = dict(Cmd=[[], ['/bin/sh'], '', False, {}],
                        OnBuild=[[], ['RUN other'], '', False, {}],
                        User=[None, '0', 'root', '1000', False, [], {}],
                        Volumes=[{}, {'/data': {}}, [], '', False])
        for key, values in rejected.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    image = copy.deepcopy(ADSERVICE['inspect'])
                    image['Config'][key] = value
                    with self.assertRaises(ValueError):
                        self.verify(image)

    def test_explicit_export_fields_are_never_normalized_or_dropped(self):
        exported_values = dict(Cmd=[None, ['/safe']], OnBuild=[None, ['RUN safe']],
                               User=[None, '', '1000'], Volumes=[None, {'/data': {}}])
        for key, values in exported_values.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    config = json.loads(ADSERVICE['configRaw'])
                    config['config'][key] = value
                    before = copy.deepcopy(config)
                    image = copy.deepcopy(ADSERVICE['inspect'])
                    image['Config'][key] = value
                    self.assertEqual(self.verify(image, config), ADSERVICE['configDigest'])
                    del image['Config'][key]
                    with self.assertRaises(ValueError):
                        self.verify(image, config)
                    image['Config'][key] = 'changed'
                    with self.assertRaises(ValueError):
                        self.verify(image, config)
                    self.assertEqual(config, before)

    def test_unknown_fields_and_real_config_changes_still_fail(self):
        mutations = [
            lambda c: c.update(Unknown=None),
            lambda c: c.update(Hostname=''),
            lambda c: c.update(WorkingDir=''),
            lambda c: c.update(Entrypoint=None),
            lambda c: c.update(Entrypoint=['/other']),
            lambda c: c['Env'].reverse(),
            lambda c: c['Env'].append('ADDED=value'),
            lambda c: c['Labels'].update({'org.opencontainers.image.revision': 'wrong'}),
            lambda c: c.pop('ExposedPorts'),
        ]
        for number, mutate in enumerate(mutations):
            with self.subTest(number=number):
                image = copy.deepcopy(ADSERVICE['inspect'])
                mutate(image['Config'])
                with self.assertRaises(ValueError):
                    self.verify(image)
        for value in (None, [], ''):
            with self.subTest(config=value):
                image = copy.deepcopy(ADSERVICE['inspect'])
                image['Config'] = value
                with self.assertRaises(ValueError):
                    self.verify(image)

    def test_added_defaults_never_bypass_identity_platform_or_layer_checks(self):
        mutations = [
            lambda i: i.update(Id='sha256:' + '0' * 64),
            lambda i: i.update(Id=ADSERVICE['manifestDigest']),
            lambda i: i.update(Descriptor=dict(digest=ADSERVICE['configDigest'],
                                              mediaType='application/vnd.oci.image.manifest.v1+json')),
            lambda i: i.update(Descriptor=dict(digest=ADSERVICE['manifestDigest'],
                                              mediaType='application/vnd.oci.image.index.v1+json')),
            lambda i: i.update(Os='other'),
            lambda i: i.update(Architecture='arm64'),
            lambda i: i['RootFS']['Layers'].reverse(),
            lambda i: i['RootFS']['Layers'].pop(),
            lambda i: i['RootFS'].update(Type='other'),
        ]
        for number, mutate in enumerate(mutations):
            with self.subTest(number=number):
                image = copy.deepcopy(ADSERVICE['inspect'])
                mutate(image)
                with self.assertRaises(ValueError):
                    self.verify(image)
