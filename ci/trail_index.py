"""Offline, content-addressed Trail Supply publication sets; never publish images."""
import copy
import json
from pathlib import Path
import re
import tempfile

from . import online_shop as producer
from . import build_output


def retained(root, name):
    producer.safe_path(name)
    root = Path(root)
    path = root / name
    producer.require(path.resolve().is_relative_to(root.resolve()) and path.is_file() and
                     not any(p.is_symlink() for p in [path, *path.parents]), 'unsafe retained file')
    producer.require(path.stat().st_size <= 8 * 1024 * 1024, 'retained JSON exceeds size limit')
    return path.read_bytes()


def reference(value):
    from . import trail_supply as trail
    producer.require(isinstance(value, dict) and set(value) == {
        'repository', 'runId', 'url', 'attempt', 'toolingRevision', 'workflowRevision', 'workflowRef'},
        'invalid producing reference')
    producer.require(value['repository'] == producer.CI_REPOSITORY and type(value['runId']) is int and
                     value['runId'] > 0 and type(value['attempt']) is int and value['attempt'] == 1 and
                     re.fullmatch('[0-9a-f]{40}', value['toolingRevision']) and
                     value['workflowRevision'] == value['toolingRevision'] and value['workflowRef'] == trail.WORKFLOW and
                     value['url'] == f"https://github.com/{producer.CI_REPOSITORY}/actions/runs/{value['runId']}",
                     'untrusted producing reference')


def set_basis(entries):
    from .trail_supply import PROFILE, COMPONENT_PROFILE
    identity = {key: PROFILE[key] for key in ('repository', 'workloadPath', 'version', 'sourceRevision',
                'handoffRevision', 'releaseRecordSha256', 'contractSha256', 'fullPlanSha256', 'platform')}
    identity.update(publicationSetIdentityVersion=1, destinationPrefix=COMPONENT_PROFILE['destinationPrefix'])
    identity['results'] = sorted([dict(componentId=e['componentId'], sha256=e['sha256']) for e in entries],
                                 key=lambda e: e['componentId'])
    return identity


def set_identity(entries):
    identity = set_basis(entries)
    return 'trail-supply-' + identity['version'] + '-set-sha256-' + producer.sha(producer.encoded(identity))


def verify_bundle(root, index=None):
    """Verify a v1 frontend or v2 dispatch bundle, including each claimed result."""
    from . import trail_supply as trail
    p = trail.PROFILE
    raw_index = retained(root, 'publication-index.json') if index is None else producer.encoded(index)
    index = json.loads(raw_index)
    version = index.get('publicationIndexVersion')
    producer.require(type(version) is int and version in (1, 2), 'unsupported publication index version')
    producer.require(version == 1 or index.get('indexKind') == 'dispatch', 'use original dispatch bundles as inputs')
    profile = p if index.get('profile') == p['profile'] else trail.COMPONENT_PROFILE
    producer.require(index.get('profile') == profile['profile'] and
                     index.get('profileSha256') == trail.profile_identity(profile), 'bundle profile mismatch')
    for field, key in [('workload', 'workloadPath'), ('version', 'version'), ('sourceRepository', 'repository'),
                       ('sourceRevision', 'sourceRevision'), ('handoffRevision', 'handoffRevision'),
                       ('releaseRecordSha256', 'releaseRecordSha256'), ('platform', 'platform')]:
        producer.require(index.get(field) == p[key], 'incompatible publication source')
    files = {'publication-index.json': raw_index}

    def load(name, expected=None):
        raw = retained(root, name)
        if expected is not None:
            producer.require(producer.sha(raw) == expected, 'retained file hash mismatch')
        files[name] = raw
        return json.loads(raw)

    def descriptor(key, name, expected):
        producer.require(index.get(key) == dict(path=name, sha256=expected), 'retained plan descriptor mismatch')
        return load(name, expected)

    full = descriptor('fullPlan', 'full-plan.json', p['fullPlanSha256'])
    descriptor('releaseRecord', 'source-release.json', p['releaseRecordSha256'])
    components = {c['id']: c for c in full['components']}
    expected = list(components)
    producer.require(len(expected) == 11 and len(components) == len(full['components']), 'invalid full component membership')
    producer.require(index.get('expectedComponents') == expected, 'index expected membership mismatch')
    plan_descriptor = index.get('selectionPlan', {})
    producer.require(set(plan_descriptor) == {'path', 'sha256'} and plan_descriptor['path'] == 'plan.json',
                     'invalid selection plan descriptor')
    plan = load('plan.json', plan_descriptor['sha256'])
    selected = [c['id'] for c in plan['components']]
    producer.require(selected and selected == sorted(set(selected)) and set(selected) <= set(expected),
                     'invalid selected membership')
    producer.require(plan == (full | {'components': [c for c in full['components'] if c['id'] in selected]}),
                     'selection plan differs from pinned full plan')
    reference(index.get('request'))
    producer.require(index.get('request') == index.get('build'), 'dispatch jobs must belong to the same run')
    if version == 1:
        producer.require(profile['profile'] == p['profile'] and selected == ['frontend'], 'unsupported legacy index')
    else:
        producer.require(profile['profile'] == trail.COMPONENT_PROFILE['profile'] and
                         type(index.get('publicationSetIdentityVersion')) is int and index['publicationSetIdentityVersion'] == 1 and
                         index.get('requestedComponents') == selected and
                         index.get('producerOutcome') in ('success', 'failed'), 'invalid dispatch outcome/selection')
    entries = []
    for record in index['results']:
        component_id = record.get('componentId')
        producer.require(component_id in selected and component_id not in [e['componentId'] for e in entries],
                         'unknown or duplicate publication result')
        name = component_id + '.result.json'
        producer.require(record.get('path') == name, 'invalid result path')
        result = load(name, record['sha256'])
        c = components[component_id]
        producer.require(type(result.get('buildResultVersion')) is int and result['buildResultVersion'] == 1 and
                         result.get('status') == 'published-and-verified' and
                         result.get('componentId') == component_id, 'unsuccessful or mismatched component result')
        for field, key in [('sourceRepository', 'repository'), ('sourceRevision', 'sourceRevision'),
                           ('workloadPath', 'workloadPath'), ('platform', 'platform'), ('sourceVersion', 'version'),
                           ('handoffRevision', 'handoffRevision'), ('fullPlanSha256', 'fullPlanSha256')]:
            producer.require(result.get(field) == p[key], 'component source mismatch')
        producer.require(result.get('profile') == profile['profile'] and
                         result.get('request') == index['request'] and result.get('build') == index['build'] and
                         result.get('planSha256') == plan_descriptor['sha256'], 'component producing reference mismatch')
        producer.require(type(result.get('contract', {}).get('version')) is int and
                         result.get('contract') == dict(version=p['contractVersion'],
                         path=p['workloadPath'] + '/build.contract.json', sha256=p['contractSha256']), 'contract mismatch')
        producer.require(all(result.get(k) == c[k] for k in ('buildContext', 'dockerfile', 'target')) and
                         result.get('effectiveArguments') == c['buildArguments'], 'component build inputs mismatch')
        image = result['image']
        producer.require(record.get('image') == image and image['repository'] == trail.destinations([component_id])[component_id]
                         and image.get('indexDigest') is None, 'publication destination/image mismatch')
        run = result['request']
        producer.require(image['tag'] == f"sha-{p['sourceRevision']}-q{run['runId']}a1-b{run['runId']}a1", 'image tag mismatch')
        for key in ('manifestDigest', 'configDigest', 'localImageId'):
            build_output.digest(image[key])
        output = result['buildOutput']
        for key, suffix, digest in [('manifestFile', '.export-manifest.json', output['manifestDigest']),
                                    ('configFile', '.export-config.json', image['configDigest'])]:
            producer.require(output[key] == component_id + suffix, 'invalid export path')
            load(output[key], build_output.digest(digest).split(':')[1])
        manifest = json.loads(files[output['manifestFile']])
        config = json.loads(files[output['configFile']])
        producer.require(output['configDigest'] == image['configDigest'] == manifest['config']['digest'] and
                         config['os'] + '/' + config['architecture'] == p['platform'] and
                         config['config']['Labels']['org.opencontainers.image.revision'] == p['sourceRevision'],
                         'exported image identity mismatch')
        producer.require(image['localImageId'] in (output['manifestDigest'], image['configDigest']) and
                         image.get('pulledImageId', image['localImageId']) in (image['manifestDigest'], image['configDigest']),
                         'loaded/pulled image identity mismatch')
        registry = result.get('registryManifest')
        if registry is not None:
            producer.require(registry == dict(path=component_id + '.registry-manifest.json',
                             sha256=image['manifestDigest'].split(':')[1]), 'registry manifest descriptor mismatch')
            published = load(registry['path'], registry['sha256'])
        elif version == 1:
            # Existing successful frontend artifacts predate retained registry bytes.
            legacy = Path(root) / 'registry-manifest.json'
            published = load('registry-manifest.json', image['manifestDigest'].split(':')[1]) if legacy.exists() else None
        else:
            raise ValueError('components profile requires retained registry manifest bytes')
        if published is not None:
            producer.require(published.get('schemaVersion') == 2 and published.get('mediaType') in build_output.IMAGE_TYPES and
                             'manifests' not in published and published['config']['digest'] == image['configDigest'],
                             'published single-image config mismatch')
        entries.append(dict(componentId=component_id, path=name, sha256=record['sha256'],
                            sourceRepository=p['repository'], sourceRevision=p['sourceRevision'],
                            workloadPath=p['workloadPath'], platform=p['platform'], profile=profile['profile'],
                            profileSha256=trail.profile_identity(profile), request=result['request'], build=result['build'],
                            selectionPlan=plan_descriptor, image=image, registryManifestRetained=published is not None))
    published_ids = sorted(e['componentId'] for e in entries)
    complete = published_ids == expected
    producer.require(index.get('publishedComponents') == published_ids and type(index.get('complete')) is bool and
                     index['complete'] == complete and index.get('status') == ('complete' if complete else 'partial'),
                     'invalid partial/complete membership')
    if version == 2:
        producer.require(index.get('publicationSetIdentity') == set_basis(entries) and
                         index.get('publicationSetId') == set_identity(entries), 'publication set identity mismatch')
        producer.require(index['producerOutcome'] == 'failed' or published_ids == selected, 'missing successful selected result')
        for failure in index.get('failures', []):
            name = failure['componentId'] + '.failure.json'
            producer.require(failure['componentId'] in selected and failure['componentId'] not in published_ids and
                             failure['path'] == name, 'invalid failure membership')
            record = load(name, failure['sha256'])
            producer.require(record.get('status') == 'failed' and record.get('componentId') == failure['componentId'],
                             'invalid component failure record')
    return dict(index=index, entries=entries, files=files, bundleId=producer.sha(raw_index), expected=expected)


def dispatch_index(output, data, reference_value, failed=False):
    from .trail_supply import PROFILE
    results, failures = [], []
    for c in data['plan']['components']:
        name = c['id'] + '.result.json'
        if (output / name).exists():
            result = json.loads(retained(output, name))
            producer.require(result.get('request') == data['request'] and result.get('build') == reference_value,
                             'component run mismatch')
            result.update(profile=data['profile'], sourceVersion=PROFILE['version'],
                          handoffRevision=PROFILE['handoffRevision'], fullPlanSha256=PROFILE['fullPlanSha256'])
            producer.write(output / name, result)
            results.append(dict(componentId=c['id'], path=name, sha256=producer.sha(retained(output, name)), image=result['image']))
        failure = c['id'] + '.failure.json'
        if (output / failure).exists():
            failures.append(dict(componentId=c['id'], path=failure, sha256=producer.sha(retained(output, failure))))
    published = sorted(r['componentId'] for r in results)
    expected = [c['id'] for c in data['fullPlan']['components']]
    complete = published == expected
    index = dict(publicationIndexVersion=2, publicationSetIdentityVersion=1,
                 indexKind='dispatch', producerOutcome='failed' if failed else 'success',
                 publicationSetIdentity=set_basis(results), publicationSetId=set_identity(results), status='complete' if complete else 'partial', complete=complete,
                 workload=PROFILE['workloadPath'], version=PROFILE['version'], sourceRepository=PROFILE['repository'],
                 sourceRevision=PROFILE['sourceRevision'], handoffRevision=PROFILE['handoffRevision'],
                 releaseRecordSha256=PROFILE['releaseRecordSha256'], platform=PROFILE['platform'],
                 profile=data['profile'], profileSha256=data['profileSha256'],
                 fullPlan=dict(path='full-plan.json', sha256=PROFILE['fullPlanSha256']),
                 selectionPlan=dict(path='plan.json', sha256=data['planSha256']),
                 releaseRecord=dict(path='source-release.json', sha256=PROFILE['releaseRecordSha256']),
                 request=data['request'], build=reference_value, expectedComponents=expected,
                 requestedComponents=[c['id'] for c in data['plan']['components']], publishedComponents=published,
                 results=results, failures=failures)
    verify_bundle(output, index)
    producer.write(output / 'publication-index.json', index)
    return index


def aggregate(bundles, output, require_complete=False):
    """Use original dispatch bundles; reject duplicates, do not overwrite a set."""
    from .trail_supply import PROFILE
    output = Path(output)
    producer.require(not output.exists(), 'publication set output must be new')
    checked = [verify_bundle(Path(b)) for b in bundles]
    entries, seen = [], set()
    for bundle in checked:
        for entry in bundle['entries']:
            producer.require(entry['componentId'] not in seen, 'duplicate component across dispatches')
            seen.add(entry['componentId'])
            prefix = 'bundles/' + bundle['bundleId'] + '/'
            entry = copy.deepcopy(entry)
            entry['path'] = prefix + entry['path']
            entry['selectionPlan'] = dict(path=prefix + entry['selectionPlan']['path'], sha256=entry['selectionPlan']['sha256'])
            entries.append(entry)
    producer.require(entries, 'publication set has no verified results')
    expected = checked[0]['expected']
    complete = sorted(seen) == expected
    producer.require(not require_complete or complete, 'publication set is missing components')
    entries.sort(key=lambda e: e['componentId'])
    index = dict(publicationIndexVersion=2, publicationSetIdentityVersion=1,
                 indexKind='publication-set', publicationSetIdentity=set_basis(entries), publicationSetId=set_identity(entries),
                 status='complete' if complete else 'partial', complete=complete,
                 workload=PROFILE['workloadPath'], version=PROFILE['version'], sourceRepository=PROFILE['repository'],
                 sourceRevision=PROFILE['sourceRevision'], handoffRevision=PROFILE['handoffRevision'],
                 contractSha256=PROFILE['contractSha256'], fullPlanSha256=PROFILE['fullPlanSha256'],
                 platform=PROFILE['platform'], expectedComponents=expected, publishedComponents=sorted(seen),
                 missingComponents=sorted(set(expected) - seen), results=entries,
                 fullPlan=dict(path='full-plan.json', sha256=PROFILE['fullPlanSha256']),
                 releaseRecord=dict(path='source-release.json', sha256=PROFILE['releaseRecordSha256']),
                 bundles=[dict(path='bundles/' + b['bundleId'] + '/publication-index.json',
                               sha256=b['bundleId'], producerOutcome=b['index'].get('producerOutcome', 'success'))
                          for b in sorted(checked, key=lambda b: b['bundleId'])])
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='publication-set-', dir=output.parent) as directory:
        staging = Path(directory) / 'set'
        staging.mkdir()
        for bundle in checked:
            destination = staging / 'bundles' / bundle['bundleId']
            destination.mkdir(parents=True)
            for name, raw in bundle['files'].items():
                (destination / name).write_bytes(raw)
        for name in ('full-plan.json', 'source-release.json'):
            (staging / name).write_bytes(checked[0]['files'][name])
        producer.write(staging / 'publication-index.json', index)
        staging.rename(output)
    return index
