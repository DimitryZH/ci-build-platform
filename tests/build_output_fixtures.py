"""Synthetic byte-addressed image output using the observed failure metadata shape."""
import copy
import hashlib
import io
import json
from pathlib import Path
import tarfile

OBSERVED = json.loads((Path(__file__).parent / 'fixtures/buildx-oci-load-metadata.json').read_bytes())


def encoded(value):
    return json.dumps(value, separators=(',', ':')).encode()


def image_archive(path, tag, revision, include_config=True, mutate=None):
    layer = b'\0' * 1024  # A minimal empty tar layer, not an application image.
    layer_digest = 'sha256:' + hashlib.sha256(layer).hexdigest()
    layer_path = 'blobs/sha256/' + layer_digest.split(':')[1]
    config = encoded(dict(os='linux', architecture='amd64',
                          config=dict(Labels={'org.opencontainers.image.revision': revision}),
                          rootfs=dict(type='layers', diff_ids=[layer_digest])))
    config_digest = 'sha256:' + hashlib.sha256(config).hexdigest()
    config_path = 'blobs/sha256/' + config_digest.split(':')[1]
    manifest = encoded(dict(schemaVersion=2, mediaType='application/vnd.oci.image.manifest.v1+json',
                            config=dict(mediaType='application/vnd.oci.image.config.v1+json',
                                        digest=config_digest, size=len(config)),
                            layers=[dict(mediaType='application/vnd.oci.image.layer.v1.tar',
                                         digest=layer_digest, size=len(layer))]))
    digest = 'sha256:' + hashlib.sha256(manifest).hexdigest()
    descriptor = dict(mediaType='application/vnd.oci.image.manifest.v1+json', digest=digest, size=len(manifest),
                      platform=dict(os='linux', architecture='amd64'))
    files = {'oci-layout': encoded({'imageLayoutVersion': '1.0.0'}),
             'index.json': encoded(dict(schemaVersion=2, manifests=[descriptor])),
             'manifest.json': encoded([dict(Config=config_path, Layers=[layer_path], RepoTags=[tag])]),
             'blobs/sha256/' + digest.split(':')[1]: manifest, config_path: config, layer_path: layer}
    metadata = copy.deepcopy(OBSERVED)
    metadata.update({'containerimage.digest': digest, 'containerimage.descriptor': descriptor, 'image.name': tag})
    if include_config:
        metadata['containerimage.config.digest'] = config_digest
    if mutate:
        mutate(files, metadata)
    with tarfile.open(path, 'w') as archive:
        for name, raw in files.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(raw)
            archive.addfile(entry, io.BytesIO(raw))
    return config_digest, metadata
