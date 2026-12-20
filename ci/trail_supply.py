"""Reviewed frontend-only Trail Supply producer; no arbitrary source selection."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys

from ci import online_shop as producer
from ci import owner_execution

PROFILE_PATH = Path(__file__).resolve().parents[1] / 'cloudrun-controller/app/trail-profile.json'
PROFILE = json.loads(PROFILE_PATH.read_bytes())
PROFILE_SHA256 = producer.sha(producer.encoded(PROFILE))
WORKFLOW = owner_execution.REPOSITORY + '/.github/workflows/trail-supply.yml@refs/heads/main'


def policy(env, inputs):
    owner_execution.validate_context(env, WORKFLOW)
    producer.require(isinstance(inputs, dict) and set(inputs) == {'profile', 'reviewed'} and
                     inputs['profile'] == PROFILE['profile'] and inputs['reviewed'] is True,
                     'explicit review of the exact frontend profile required')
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


def controller_request(reference):
    return dict(request_version=2, run_id=reference['runId'], profile=PROFILE['profile'],
                profile_sha256=PROFILE_SHA256)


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


def plans(root):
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
    with producer.git_diagnostics.operation('selection-plan-git'):
        selected = module.plan(root, revision, PROFILE['components'], PROFILE['platform'])
    for plan, expected_hash in ((full, PROFILE['fullPlanSha256']),
                                (selected, PROFILE['selectionPlanSha256'])):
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


def selection():
    return dict(kind='trail-supply', sourceRevision=PROFILE['sourceRevision'],
                components=PROFILE['components'], platform=PROFILE['platform'], buildArguments=[])


def prepare_source(root, requested):
    producer.require(requested == selection(), 'selection outside reviewed frontend profile')
    _, selected = plans(root)
    return selected, PROFILE['destinations']


def envelope(root, reference):
    full, selected = plans(root)
    return dict(requestVersion=2, profile=PROFILE['profile'], profileSha256=PROFILE_SHA256,
                request=reference, selection=selection(), plan=selected,
                planSha256=PROFILE['selectionPlanSha256'], fullPlan=full,
                fullPlanSha256=PROFILE['fullPlanSha256'], contractSha256=PROFILE['contractSha256'],
                destinations=PROFILE['destinations'], sourceRelease=source_metadata(root, fetch=False),
                handoffRevision=PROFILE['handoffRevision'], releaseRecordSha256=PROFILE['releaseRecordSha256'])


def validate(root, data, reference):
    # Exact equality rejects extra fields, artifact swapping and identity/hash drift.
    producer.require(data == envelope(root, reference), 'request/plan/profile correlation mismatch')


def publication_index(output, data, reference):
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['policy', 'request', 'validate', 'build'])
    parser.add_argument('--phase', choices=['request', 'build'])
    parser.add_argument('--source', type=Path)
    parser.add_argument('--handoff', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_bytes())
    # workflow_dispatch stores booleans as strings in the event payload.
    inputs = event.get('inputs', {})
    reviewed = inputs.get('reviewed')
    inputs = inputs | {'reviewed': reviewed == 'true' if isinstance(reviewed, str) else reviewed}
    reference = policy(os.environ, inputs)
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
            data = envelope(args.source, reference)
        except producer.git_diagnostics.GitError as error:
            producer.record_failure(args.output, error)
            raise
        producer.write(args.output / 'request.json', data)
        producer.write(args.output / 'controller.json', controller_request(reference))
        return
    args.output.mkdir(parents=True, exist_ok=True)
    try:
        data = json.loads(args.handoff.read_bytes())
        if args.operation == 'validate':
            producer.materialize(args.source, PROFILE['sourceRevision'], PROFILE['workloadPath'])
            source_metadata(args.source)
        validate(args.source, data, reference)
        producer.write(args.output / 'request.json', data)
        producer.write(args.output / 'plan.json', data['plan'])
        producer.write(args.output / 'full-plan.json', data['fullPlan'])
        (args.output / 'source-release.json').write_bytes(release_bytes(args.source))
        if args.operation == 'build':
            producer.publish(args.source, data, reference, args.output,
                             execute=producer.logged_executor(args.output), prepare_source=prepare_source)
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
