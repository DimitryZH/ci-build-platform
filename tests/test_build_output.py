import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from ci import build_output
from build_output_fixtures import OBSERVED, image_archive

REVISION = 'e6a3be1aedebbca3573e7811bda8ceeb7f986c29'
TAG = 'docker.io/dmitryzhuravlev/trail-supply-frontend:fixture'


class BuildOutputTests(unittest.TestCase):
    def test_actual_failure_metadata_has_manifest_without_config_digest(self):
        self.assertNotIn('containerimage.config.digest', OBSERVED)
        self.assertEqual(OBSERVED['containerimage.digest'],
                         'sha256:3a74be99350afa454338169d8b6904bf17504e6993346e2561f60c385018da74')
        self.assertEqual(OBSERVED['containerimage.descriptor']['mediaType'],
                         'application/vnd.oci.image.manifest.v1+json')

    def test_derive_config_from_verified_output_with_or_without_metadata_field(self):
        for include in (False, True):
            with self.subTest(include=include), tempfile.TemporaryDirectory() as directory:
                output = Path(directory)
                config, metadata = image_archive(output / 'image.tar', TAG, REVISION, include)
                result = build_output.verify(output / 'image.tar', metadata, TAG, 'linux/amd64',
                                             REVISION, output, 'frontend')
                self.assertEqual(result['configDigest'], config)
                self.assertEqual(result['metadataConfigDigestPresent'], include)
                self.assertEqual('sha256:' + hashlib.sha256((output / result['configFile']).read_bytes()).hexdigest(), config)
                self.assertEqual('sha256:' + hashlib.sha256((output / result['manifestFile']).read_bytes()).hexdigest(),
                                 metadata['containerimage.digest'])

    def test_mismatched_metadata_archive_and_load_entries_fail_closed(self):
        def corrupt_config(files, metadata):
            name = next(n for n, raw in files.items() if raw.startswith(b'{"os"'))
            files[name] = files[name].replace(b'linux', b'linuz')
        def corrupt_layer(files, metadata):
            name = next(n for n, raw in files.items() if raw == b'\0' * 1024)
            files[name] = b'x' + files[name][1:]
        def duplicate_selection(files, metadata):
            data = json.loads(files['index.json'])
            data['manifests'] *= 2
            files['index.json'] = json.dumps(data).encode()
        def wrong_load(files, metadata):
            data = json.loads(files['manifest.json'])
            data[0]['RepoTags'] = ['external/unreviewed:tag']
            files['manifest.json'] = json.dumps(data).encode()
        def wrong_load_config(files, metadata):
            data = json.loads(files['manifest.json'])
            data[0]['Config'] = '../other.json'
            files['manifest.json'] = json.dumps(data).encode()
        def unknown_layer(files, metadata):
            data = json.loads(files['manifest.json'])
            data[0]['Layers'] = ['unverified-layer']
            files['manifest.json'] = json.dumps(data).encode()
        mutations = [
            lambda f, m: m.update({'containerimage.config.digest': 'sha256:' + '0' * 64}),
            lambda f, m: m.update({'containerimage.config.digest': 'invalid'}),
            lambda f, m: m.update({'containerimage.config.digest': None}),
            lambda f, m: m.update({'containerimage.digest': 'sha256:' + '0' * 64}),
            lambda f, m: m.pop('containerimage.digest'),
            lambda f, m: m['containerimage.descriptor'].update(size=1),
            lambda f, m: m['containerimage.descriptor'].update(platform={'os': 'linux', 'architecture': 'arm64'}),
            lambda f, m: f.update({'../escape': b'invalid'}),
            corrupt_config, corrupt_layer, duplicate_selection, wrong_load, wrong_load_config, unknown_layer]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index), tempfile.TemporaryDirectory() as directory:
                output = Path(directory)
                _, metadata = image_archive(output / 'image.tar', TAG, REVISION, False, mutate)
                with self.assertRaises((ValueError, KeyError)):
                    build_output.verify(output / 'image.tar', metadata, TAG, 'linux/amd64', REVISION, output, 'frontend')

    def test_wrong_platform_or_revision_never_accepts_export(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            _, metadata = image_archive(output / 'image.tar', TAG, REVISION, False)
            for platform, revision in [('linux/arm64', REVISION), ('linux/amd64', 'f' * 40)]:
                with self.subTest(platform=platform), self.assertRaises(ValueError):
                    build_output.verify(output / 'image.tar', metadata, TAG, platform, revision, output, 'frontend')

    def test_links_and_duplicate_archive_members_rejected_without_extraction(self):
        for kind in ('symlink', 'duplicate'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                output = Path(directory)
                _, metadata = image_archive(output / 'image.tar', TAG, REVISION, False)
                with tarfile.open(output / 'image.tar', 'a') as archive:
                    entry = tarfile.TarInfo('index.json' if kind == 'duplicate' else 'link')
                    if kind == 'symlink':
                        entry.type = tarfile.SYMTYPE
                        entry.linkname = '/outside'
                        archive.addfile(entry)
                    else:
                        entry.size = 2
                        archive.addfile(entry, io.BytesIO(b'{}'))
                with self.assertRaises(ValueError):
                    build_output.verify(output / 'image.tar', metadata, TAG, 'linux/amd64', REVISION, output, 'frontend')
