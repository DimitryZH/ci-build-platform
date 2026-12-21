"""Verify one OCI-compatible Docker build archive without extracting it."""
import hashlib
import json
from pathlib import PurePosixPath
import re
import tarfile

IMAGE_TYPES = {'application/vnd.oci.image.manifest.v1+json',
               'application/vnd.docker.distribution.manifest.v2+json'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    require(isinstance(value, str) and re.fullmatch(r'sha256:[0-9a-f]{64}', value),
            'invalid exported image digest')
    return value


def _inspect_config_matches(inspected, exported):
    """Allow only observed Docker defaults added to absent export fields."""
    if not isinstance(inspected, dict) or not isinstance(exported, dict):
        return False
    expected = dict(exported)
    for key, default in {'Cmd': None, 'OnBuild': None, 'User': '', 'Volumes': None}.items():
        if key not in expected and key in inspected and inspected[key] == default:
            expected[key] = default
    return inspected == expected


def inspect_identity(image, manifest_digest, manifest, config_digest, config):
    """Accept classic config IDs or descriptor-backed containerd manifest IDs."""
    image_id = digest(image.get('Id'))
    require(manifest['config']['digest'] == config_digest, 'manifest config identity mismatch')
    descriptor = image.get('Descriptor')
    if descriptor is not None:
        require(descriptor.get('digest') == manifest_digest and
                descriptor.get('mediaType') == manifest['mediaType'] and
                descriptor['mediaType'] in IMAGE_TYPES, 'inspected manifest descriptor mismatch')
    require(image_id == config_digest or (image_id == manifest_digest and descriptor is not None),
            'inspected image ID differs from verified config/manifest identity')
    require(image.get('Os') == config['os'] and image.get('Architecture') == config['architecture'] and
            _inspect_config_matches(image.get('Config'), config['config']) and
            image.get('RootFS') == dict(Type=config['rootfs']['type'], Layers=config['rootfs']['diff_ids']),
            'inspected platform/config/layer chain differs from verified config')
    return image_id


def verify(archive, metadata, tag, platform, revision, output, component_id):
    """Bind Buildx manifest metadata to config/layer bytes, then to Docker load."""
    exported = digest(metadata.get('containerimage.digest'))
    with tarfile.open(archive, 'r:') as tar:
        entries = tar.getmembers()
        names = [entry.name for entry in entries]
        require(len(names) == len(set(names)) and len(names) <= 100000, 'duplicate/excessive archive members')
        for entry in entries:
            path = PurePosixPath(entry.name)
            require(entry.isfile() or entry.isdir(), 'nonregular archive member')
            require(not path.is_absolute() and '..' not in path.parts and '\\' not in entry.name and
                    ':' not in entry.name and str(path) == entry.name, 'unsafe archive member path')

        def raw(name):
            entry = tar.getmember(name)
            require(entry.isfile() and entry.size <= 16 * 1024 * 1024, 'invalid/oversized image JSON')
            with tar.extractfile(entry) as stream:
                return stream.read()

        def blob(descriptor, json_blob=False):
            key = digest(descriptor['digest'])
            name = 'blobs/sha256/' + key.split(':')[1]
            entry = tar.getmember(name)
            require(entry.isfile() and type(descriptor['size']) is int and entry.size == descriptor['size'],
                    'exported blob size mismatch')
            hasher = hashlib.sha256()
            with tar.extractfile(entry) as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    hasher.update(chunk)
            require('sha256:' + hasher.hexdigest() == key, 'exported blob hash mismatch')
            return raw(name) if json_blob else name

        require(json.loads(raw('oci-layout')) == {'imageLayoutVersion': '1.0.0'}, 'unsupported image layout')
        index = json.loads(raw('index.json'))
        require(index.get('schemaVersion') == 2 and len(index['manifests']) == 1,
                'expected one exported image, not multiple images/attestations')
        descriptor = index['manifests'][0]
        require(descriptor['digest'] == exported and descriptor['mediaType'] in IMAGE_TYPES,
                'Buildx/exported manifest identity mismatch')
        if 'platform' in descriptor:
            require(descriptor['platform'].get('os', '') + '/' + descriptor['platform'].get('architecture', '') == platform,
                    'exported descriptor platform mismatch')
        manifest_bytes = blob(descriptor, True)
        reported = metadata.get('containerimage.descriptor')
        if reported is not None:
            require(all(reported.get(k) == descriptor[k] for k in ('digest', 'size', 'mediaType')),
                    'Buildx manifest descriptor mismatch')
            if 'platform' in reported:
                require(reported['platform'].get('os', '') + '/' + reported['platform'].get('architecture', '') == platform,
                        'Buildx descriptor platform mismatch')
        manifest = json.loads(manifest_bytes)
        require(manifest.get('schemaVersion') == 2 and manifest.get('mediaType') in IMAGE_TYPES and
                'manifests' not in manifest, 'expected a single exported manifest')
        config_bytes = blob(manifest['config'], True)
        built = manifest['config']['digest']
        # This field is optional for OCI exports, but a supplied value must match.
        if 'containerimage.config.digest' in metadata:
            require(digest(metadata['containerimage.config.digest']) == built, 'Buildx config digest mismatch')
        config = json.loads(config_bytes)
        require(config.get('os', '') + '/' + config.get('architecture', '') == platform and
                config['config']['Labels'].get('org.opencontainers.image.revision') == revision,
                'exported platform/source revision mismatch')
        layers = [blob(layer) for layer in manifest['layers']]
        docker_manifest = json.loads(raw('manifest.json'))
        require(isinstance(docker_manifest, list) and len(docker_manifest) == 1,
                'expected one Docker load entry')
        load = docker_manifest[0]
        require(load['Config'] == 'blobs/sha256/' + built.split(':')[1] and load['Layers'] == layers and
                isinstance(load['RepoTags'], list) and len(load['RepoTags']) == 1 and
                load['RepoTags'][0].removeprefix('docker.io/') == tag.removeprefix('docker.io/'),
                'Docker load entry differs from verified build output')

    manifest_file = component_id + '.export-manifest.json'
    config_file = component_id + '.export-config.json'
    (output / manifest_file).write_bytes(manifest_bytes)
    (output / config_file).write_bytes(config_bytes)
    return dict(manifestDigest=exported, configDigest=built, manifestFile=manifest_file,
                configFile=config_file, metadataConfigDigestPresent='containerimage.config.digest' in metadata)
