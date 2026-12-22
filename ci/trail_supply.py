"""Reviewed Trail Supply selections on singleton capacity; no arbitrary source selection."""
import argparse
import importlib.util
import json
import os
import re
from pathlib import Path
import sys

from ci import online_shop as producer
from ci import owner_execution

PROFILE_PATH = Path(__file__).resolve().parents[1] / 'cloudrun-controller/app/trail-profile.json'
PROFILE = json.loads(PROFILE_PATH.read_bytes())
PROFILE_SHA256 = producer.sha(producer.encoded(PROFILE))
WORKFLOW = owner_execution.REPOSITORY + '/.github/workflows/trail-supply.yml@refs/heads/main'
COMPONENT_PROFILE = json.loads(PROFILE_PATH.with_name('trail-components-profile.json').read_bytes())
COMPONENT_PROFILE_SHA256 = producer.sha(producer.encoded(COMPONENT_PROFILE))
for _key in ('version', 'repository', 'workloadPath', 'sourceRevision', 'sourceTag',
             'handoffRevision', 'releaseRecordSha256', 'contractSha256', 'contractVersion',
             'fullPlanSha256', 'platform'):
    producer.require(COMPONENT_PROFILE[_key] == PROFILE[_key], 'profile source policy mismatch')
producer.require(COMPONENT_PROFILE['selectionMode'] == 'explicit-contract-components' and
                 COMPONENT_PROFILE['destinationPrefix'] + 'frontend' == PROFILE['destinations']['frontend'],
                 'component publication policy mismatch')


def execution_mode(inputs):
    mode = inputs.get('mode', 'acceptance')
    producer.require(mode in ('acceptance', 'measurement-only'), 'unknown execution mode')
    return mode


def reviewed_selection(inputs):
    producer.require(isinstance(inputs, dict) and (set(inputs) - {'mode'}) in
                     ({'profile', 'reviewed'}, {'profile', 'reviewed', 'components'}) and
                     inputs['reviewed'] is True, 'explicit review of the exact profile required')
    mode = execution_mode(inputs)
    if inputs['profile'] == PROFILE['profile']:
        producer.require(mode == 'acceptance', 'measurement-only requires cartservice components selection')
        producer.require(inputs.get('components', '') == '', 'frontend profile has a fixed selection')
        return PROFILE, PROFILE['components']
    producer.require(inputs['profile'] == COMPONENT_PROFILE['profile'], 'unknown Trail Supply profile')
    text = inputs.get('components')
    producer.require(isinstance(text, str), 'explicit component selection required')
    components = text.split()
    producer.require(components and len(components) == len(set(components)) and
                     all(re.fullmatch('[a-z][a-z0-9]*', c) for c in components), 'invalid component selection')
    producer.require(mode == 'acceptance' or components == ['cartservice'],
                     'measurement-only requires cartservice components selection')
    return COMPONENT_PROFILE, sorted(components)


def profile_identity(profile):
    return PROFILE_SHA256 if profile['profile'] == PROFILE['profile'] else COMPONENT_PROFILE_SHA256


def policy(env, inputs):
    owner_execution.validate_context(env, WORKFLOW)
    reviewed_selection(inputs)
    return producer.identity(env)


def capacity(run_id, fetch_runs):
    for workflow in ('platform-smoke.yml', 'trail-supply.yml',
                     'request-runner.yml', 'build-and-push.yml'):
        page = 1
        while True:
            runs = fetch_runs(workflow, page)
            producer.require(all(r['id'] == int(run_id) or r['status'] == 'completed' for r in runs),
                             'another platform execution is active; verify cleanup before dispatch')
            if len(runs) < 100:
                break
            page += 1


def controller_request(reference, profile=None):
    profile = profile or PROFILE
    return dict(request_version=2, run_id=reference['runId'], profile=profile['profile'],
                profile_sha256=profile_identity(profile))


def source_metadata(root, fetch=True):
    """Resolve the release tag and read the record without changing the source checkout."""
    if fetch:
        producer.git(root, 'fetch', '--depth=1', 'origin',
                     'refs/tags/' + PROFILE['sourceTag'] + ':refs/tags/' + PROFILE['sourceTag'], stage='release-tag-fetch')
        producer.git(root, 'fetch', '--depth=1', 'origin', PROFILE['handoffRevision'], stage='handoff-fetch')
    resolved = producer.git(root, 'rev-parse', 'refs/tags/' + PROFILE['sourceTag'] + '^{commit}', stage='release-tag-resolve')
    producer.require(resolved.decode().strip() == PROFILE['sourceRevision'], 'source tag drift')
    raw = release_bytes(root)
    producer.require(producer.sha(raw) == PROFILE['releaseRecordSha256'], 'release record drift')
    release = json.loads(raw)
    producer.require(release['sourceReleaseVersion'] == 1 and
                     all(release[key] == PROFILE[key] for key in
                         ('version', 'repository', 'workloadPath', 'sourceRevision', 'platform')) and
                     release['tag'] == PROFILE['sourceTag'] and
                     release['planSha256'] == PROFILE['fullPlanSha256'], 'release identity mismatch')
    return release


def release_bytes(root):
    return producer.git(root, 'show', PROFILE['handoffRevision'] + ':' +
                        PROFILE['workloadPath'] + '/source-release.json', stage='release-record-read')


def plans(root, components=None):
    revision, workload = PROFILE['sourceRevision'], PROFILE['workloadPath']
    producer.verify_checkout(root, revision, workload)
    producer.require(producer.sha((root / workload / 'build.contract.json').read_bytes()) ==
                     PROFILE['contractSha256'], 'contract drift')
    spec = importlib.util.spec_from_file_location('trail_plan', root / workload / 'build_plan.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    contract = json.loads((root / workload / 'build.contract.json').read_bytes())
    with producer.git_diagnostics.operation('full-plan-git'):
        full = module.plan(root, revision, [c['id'] for c in contract['components']], PROFILE['platform'])
    components = PROFILE['components'] if components is None else components
    allowed = [c['id'] for c in contract['components']]
    producer.require(isinstance(components, list) and components and len(components) == len(set(components)) and
                     set(components) <= set(allowed), 'selection outside pinned contract')
    with producer.git_diagnostics.operation('selection-plan-git'):
        selected = module.plan(root, revision, sorted(components), PROFILE['platform'])
    producer.require(selected == (full | {'components': [c for c in full['components'] if c['id'] in components]}),
                     'selected plan differs from reviewed full plan')
    if components == PROFILE['components']:
        producer.require(producer.sha(producer.encoded(selected)) == PROFILE['selectionPlanSha256'], 'frontend plan drift')
    for plan, expected_hash in ((full, PROFILE['fullPlanSha256']),
                                (selected, producer.sha(producer.encoded(selected)))):
        producer.require(producer.sha(producer.encoded(plan)) == expected_hash, 'plan identity mismatch')
        producer.require(plan['planVersion'] == 1 and plan['contractVersion'] == PROFILE['contractVersion'] and
                         all(plan[key] == PROFILE[key] for key in
                             ('repository', 'workloadPath', 'sourceRevision', 'platform')) and
                         plan['toolingRevision'] == revision, 'unsupported plan identity')
        for component in plan['components']:
            for item in component['inputs'] + [dict(path=component['dockerfile'],
                                                   sha256=component['dockerfileSha256'])]:
                path = root / workload / producer.safe_path(item['path'])
                producer.require(producer.sha(path.read_bytes()) == item['sha256'], 'input bytes mismatch')
    return full, selected


def selection(components=None):
    return dict(kind='trail-supply', sourceRevision=PROFILE['sourceRevision'],
                components=PROFILE['components'] if components is None else components,
                platform=PROFILE['platform'], buildArguments=[])


def destinations(components):
    result = {c: COMPONENT_PROFILE['destinationPrefix'] + c for c in components}
    producer.require(all(re.fullmatch('docker.io/dmitryzhuravlev/trail-supply-[a-z][a-z0-9]*', value)
                         for value in result.values()), 'destination outside Trail Supply namespace')
    return result


def prepare_source(root, requested):
    components = requested.get('components')
    producer.require(requested == selection(components), 'selection outside reviewed profile')
    _, selected = plans(root, components)
    return selected, destinations([c['id'] for c in selected['components']])


def envelope(root, reference, components=None, profile=None, mode='acceptance'):
    profile = profile or PROFILE
    components = PROFILE['components'] if components is None else components
    producer.require(mode in ('acceptance', 'measurement-only') and
                     (mode == 'acceptance' or profile == COMPONENT_PROFILE and components == ['cartservice']),
                     'invalid request execution mode')
    if profile['profile'] == PROFILE['profile']:
        producer.require(components == PROFILE['components'], 'frontend profile has a fixed selection')
    else:
        producer.require(profile == COMPONENT_PROFILE, 'unknown source policy')
    full, selected = plans(root, components)
    data = dict(requestVersion=2 if profile['profile'] == PROFILE['profile'] else 3,
                profile=profile['profile'], profileSha256=profile_identity(profile),
                request=reference, selection=selection(components), plan=selected,
                planSha256=producer.sha(producer.encoded(selected)), fullPlan=full,
                fullPlanSha256=PROFILE['fullPlanSha256'], contractSha256=PROFILE['contractSha256'],
                destinations=destinations(components), sourceRelease=source_metadata(root, fetch=False),
                handoffRevision=PROFILE['handoffRevision'], releaseRecordSha256=PROFILE['releaseRecordSha256'])
    if mode == 'measurement-only':
        data.update(requestVersion=4, mode=mode)
    return data


def validate(root, data, reference, mode='acceptance'):
    profile = PROFILE if data.get('profile') == PROFILE['profile'] else COMPONENT_PROFILE
    components = data.get('selection', {}).get('components')
    producer.require(data == envelope(root, reference, components, profile, mode), 'request/plan/profile correlation mismatch')


def _frontend_publication_index(output, data, reference):
    for name, expected in [('plan.json', PROFILE['selectionPlanSha256']),
                           ('full-plan.json', PROFILE['fullPlanSha256']),
                           ('source-release.json', PROFILE['releaseRecordSha256'])]:
        producer.require(producer.sha((output / name).read_bytes()) == expected,
                         'retained publication input hash mismatch: ' + name)
    result_path = output / 'frontend.result.json'
    result = json.loads(result_path.read_bytes())
    producer.require(result['status'] == 'published-and-verified' and result['componentId'] == 'frontend' and
                     result['sourceRevision'] == PROFILE['sourceRevision'] and
                     result['request'] == data['request'] and result['build'] == reference and
                     result['planSha256'] == PROFILE['selectionPlanSha256'] and
                     result['image']['repository'] == PROFILE['destinations']['frontend'],
                     'publication result identity mismatch')
    # Result v1 retains its selection-plan semantics; release linkage is additive.
    result.update(profile=PROFILE['profile'], sourceVersion=PROFILE['version'],
                  handoffRevision=PROFILE['handoffRevision'], fullPlanSha256=PROFILE['fullPlanSha256'])
    producer.write(result_path, result)
    producer.write(output / 'publication-index.json', dict(
        publicationIndexVersion=1, status='partial', complete=False,
        candidateId='trail-supply-1.0.0-candidate-' + str(reference['runId']),
        workload=PROFILE['workloadPath'], version=PROFILE['version'],
        sourceRepository=PROFILE['repository'], sourceRevision=PROFILE['sourceRevision'],
        handoffRevision=PROFILE['handoffRevision'], releaseRecordSha256=PROFILE['releaseRecordSha256'],
        releaseRecord=dict(path='source-release.json', sha256=PROFILE['releaseRecordSha256']),
        platform=PROFILE['platform'], profile=PROFILE['profile'], profileSha256=PROFILE_SHA256,
        fullPlan=dict(path='full-plan.json', sha256=PROFILE['fullPlanSha256']),
        selectionPlan=dict(path='plan.json', sha256=PROFILE['selectionPlanSha256']),
        expectedComponents=[c['id'] for c in data['fullPlan']['components']],
        publishedComponents=['frontend'], request=data['request'], build=reference,
        results=[dict(componentId='frontend', path=result_path.name,
                      sha256=producer.sha(result_path.read_bytes()), image=result['image'])]))


def publication_index(output, data, reference, failed=False):
    if data['profile'] == PROFILE['profile']:
        producer.require(not failed, 'frontend publication failed')
        return _frontend_publication_index(output, data, reference)
    from . import trail_index
    return trail_index.dispatch_index(output, data, reference, failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['policy', 'request', 'validate', 'build', 'measure', 'aggregate', 'inventory'])
    parser.add_argument('--phase', choices=['request', 'build'])
    parser.add_argument('--source', type=Path)
    parser.add_argument('--handoff', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--bundle', action='append', type=Path, default=[])
    parser.add_argument('--require-complete', action='store_true')
    args = parser.parse_args()
    if args.operation == 'inventory':
        producer.require(args.source is not None, 'inventory needs pinned source checkout')
        source_metadata(args.source, fetch=False)
        full, _ = plans(args.source)
        print(producer.encoded(dict(sourceRevision=PROFILE['sourceRevision'], components=[
            dict(componentId=c['id'], destination=destinations([c['id']])[c['id']])
            for c in full['components']])).decode(), end='')
        return
    if args.operation == 'aggregate':
        from . import trail_index
        producer.require(args.output is not None and args.bundle, 'aggregate needs bundles and new output')
        trail_index.aggregate(args.bundle, args.output, args.require_complete)
        return
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_bytes())
    # workflow_dispatch stores booleans as strings in the event payload.
    inputs = event.get('inputs', {})
    reviewed = inputs.get('reviewed')
    inputs = inputs | {'reviewed': reviewed == 'true' if isinstance(reviewed, str) else reviewed}
    reference = policy(os.environ, inputs)
    profile, components = reviewed_selection(inputs)
    mode = execution_mode(inputs)
    producer.require(args.operation != 'build' or mode == 'acceptance', 'measurement-only cannot build')
    producer.require(args.operation != 'measure' or mode == 'measurement-only', 'measure requires measurement-only dispatch')
    if args.operation == 'policy':
        if args.phase == 'request':
            capacity(reference['runId'], lambda workflow, page: producer.github_runs(
                workflow, page, os.environ['GH_READ_TOKEN']))
        return
    if args.operation == 'request':
        args.output.mkdir(parents=True, exist_ok=False)
        try:
            producer.materialize(args.source, PROFILE['sourceRevision'], PROFILE['workloadPath'])
            source_metadata(args.source)
            data = envelope(args.source, reference, components, profile, mode)
        except producer.git_diagnostics.GitError as error:
            producer.record_failure(args.output, error)
            raise
        producer.write(args.output / 'request.json', data)
        producer.write(args.output / 'controller.json', controller_request(reference, profile))
        return
    args.output.mkdir(parents=True, exist_ok=True)
    try:
        data = json.loads(args.handoff.read_bytes())
        if args.operation == 'validate':
            producer.materialize(args.source, PROFILE['sourceRevision'], PROFILE['workloadPath'])
            source_metadata(args.source)
        producer.require(data.get('profile') == profile['profile'] and data.get('selection') == selection(components),
                         'artifact differs from dispatched selection')
        validate(args.source, data, reference, mode)
        producer.write(args.output / 'request.json', data)
        producer.write(args.output / 'plan.json', data['plan'])
        producer.write(args.output / 'full-plan.json', data['fullPlan'])
        (args.output / 'source-release.json').write_bytes(release_bytes(args.source))
        if args.operation == 'measure':
            from . import memory_budget
            memory_budget.measure(args.output, reference)
            return
        if args.operation == 'build':
            from . import memory_budget
            execute = producer.logged_executor(args.output)
            try:
                producer.publish(args.source, data, reference, args.output,
                                 execute=execute, prepare_source=prepare_source,
                                 build_scope=lambda component: memory_budget.scope(component, args.output, execute))
            except Exception:
                if profile['profile'] == COMPONENT_PROFILE['profile']:
                    publication_index(args.output, data, reference, failed=True)
                raise
            publication_index(args.output, data, reference)
    except Exception as error:
        producer.record_failure(args.output, error)
        raise


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    try:
        main()
    except Exception as error:
        print('Trail Supply operation failed: ' + (str(error) if isinstance(error, ValueError)
                                                   else type(error).__name__), file=sys.stderr)
        sys.exit(1)
