"""Owner-only platform dispatch preparation; no application integration."""
import json
import os
from pathlib import Path
import re
import sys

REPOSITORY = 'DimitryZH/ci-build-platform'
OWNER = 'DimitryZH'
WORKFLOW = REPOSITORY + '/.github/workflows/platform-smoke.yml@refs/heads/main'


def validate_context(env, workflow=WORKFLOW):
    checks = [env.get('GITHUB_REPOSITORY') == REPOSITORY,
        env.get('GITHUB_REPOSITORY_OWNER') == OWNER,
        env.get('GITHUB_ACTOR') == OWNER, env.get('GITHUB_TRIGGERING_ACTOR') == OWNER,
        env.get('GITHUB_EVENT_NAME') == 'workflow_dispatch', env.get('GITHUB_REF') == 'refs/heads/main',
        env.get('GITHUB_WORKFLOW_REF') == workflow, env.get('GITHUB_RUN_ATTEMPT') == '1',
        env.get('GITHUB_WORKFLOW_SHA') == env.get('GITHUB_SHA')]
    if not all(checks):
        raise ValueError('owner workflow identity rejected')
    if not re.fullmatch('[0-9a-f]{40}', env.get('GITHUB_SHA', '')):
        raise ValueError('invalid workflow revision')
    if not re.fullmatch('[1-9][0-9]*', env.get('GITHUB_RUN_ID', '')):
        raise ValueError('invalid run ID')


def prepare(env, inputs):
    validate_context(env)
    if not isinstance(inputs, dict) or set(inputs) != {'workload_sha', 'reviewed'} or inputs['reviewed'] is not True:
        raise ValueError('explicit owner review acknowledgement required')
    sha = inputs['workload_sha']
    if not isinstance(sha, str) or not re.fullmatch('[0-9a-f]{40}', sha):
        raise ValueError('full lowercase reviewed workload SHA required')
    return {'run_id': int(env['GITHUB_RUN_ID']), 'workload_sha': sha}


def main():
    payload = prepare(os.environ, json.loads(os.environ['DISPATCH_INPUTS']))
    Path(sys.argv[1]).write_text(json.dumps(payload), encoding='utf-8')
    with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as output:
        output.write('workload_sha=' + payload['workload_sha'] + '\n')


if __name__ == '__main__':
    main()
