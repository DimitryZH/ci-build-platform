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
