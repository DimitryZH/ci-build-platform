"""Single runner lifecycle. Only the runner root is present in the runtime image."""
from flask import Flask, request, jsonify
import hmac
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

TRAIL_PROFILE = json.loads((Path(__file__).with_name('trail-profile.json')).read_bytes())
TRAIL_PROFILE_SHA256 = hashlib.sha256(
    (json.dumps(TRAIL_PROFILE, sort_keys=True, indent=2) + '\n').encode()).hexdigest()
TRAIL_COMPONENTS_PROFILE = json.loads((Path(__file__).with_name('trail-components-profile.json')).read_bytes())
TRAIL_PROFILES = {p['profile']: hashlib.sha256((json.dumps(p, sort_keys=True, indent=2) + '\n').encode()).hexdigest()
                  for p in (TRAIL_PROFILE, TRAIL_COMPONENTS_PROFILE)}


class Busy(Exception):
    pass


class UntrustedRequest(Exception):
    pass


class Cloud:
    def __init__(self, config):
        self.config = config
        self.project = config['PROJECT_ID']
        self.zone = config['TF_VAR_zone']
        self.name = 'ci-runner-' + config['TF_VAR_environment']
        self.bucket = config['RUNNER_STATE_BUCKET']
        self.prefix = config['RUNNER_STATE_PREFIX']
        self.repo = config['TF_VAR_github_org'] + '/' + config['TF_VAR_github_repo']
        self.deadline = time.monotonic() + 780

    def remaining(self, limit):
        seconds = self.deadline - time.monotonic()
        if seconds <= 0:
            raise TimeoutError('provisioning deadline expired')
        return min(limit, seconds)

    def access_token(self, cleanup=False):
        req = urllib.request.Request(
            'http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token',
            headers={'Metadata-Flavor': 'Google'})
        with urllib.request.urlopen(req, timeout=10 if cleanup else self.remaining(10)) as response:
            return json.load(response)['access_token']

    def call(self, url, method='GET', body=None, github=False, cleanup=False):
        token = self.config['GITHUB_PAT'] if github else self.access_token(cleanup=cleanup)
        headers = {'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'}
        if github:
            headers |= {'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'}
        req = urllib.request.Request(url, method=method, headers=headers,
            data=json.dumps(body).encode() if body is not None else None)
        with urllib.request.urlopen(req, timeout=10 if cleanup else self.remaining(30)) as response:
            data = response.read()
            return json.loads(data) if data else {}

    def acquire(self):
        obj = self.prefix + '/request.lock'
        url = f'https://storage.googleapis.com/upload/storage/v1/b/{self.bucket}/o?uploadType=media&ifGenerationMatch=0&name=' + urllib.parse.quote(obj, safe='')
        try:
            result = self.call(url, 'POST', {'started_at': int(time.time())})
            return result['generation']
        except urllib.error.HTTPError as error:
            if error.code == 412:
                raise Busy() from None
            raise

    def release(self, generation):
        obj = urllib.parse.quote(self.prefix + '/request.lock', safe='')
        # A bounded cleanup allowance remains after the main request deadline.
        self.call(f'https://storage.googleapis.com/storage/v1/b/{self.bucket}/o/{obj}?ifGenerationMatch={generation}', 'DELETE', cleanup=True)

    def validate_request(self, body):
        # Shared-token possession alone is not authorization to provision.
        owner = 'DimitryZH'
        if self.repo != owner + '/ci-build-platform' or not isinstance(body, dict):
            raise UntrustedRequest()
        if type(body.get('run_id')) is not int or body['run_id'] <= 0:
            raise UntrustedRequest()
        if set(body) == {'run_id', 'workload_sha'}:
            approved = self.config.get('APPROVED_WORKLOAD_SHA', '')
            workflow_sha = self.config.get('APPROVED_WORKFLOW_SHA', '')
            workflow_path = '.github/workflows/platform-smoke.yml'
            if not re.fullmatch('[0-9a-f]{40}', approved) or body['workload_sha'] != approved:
                raise UntrustedRequest()
        else:
            # The image contains the reviewed source/plan/destination allowlist.
            # A caller cannot authorize another source by supplying its own hash.
            profile = body.get('profile')
            if not isinstance(profile, str) or profile not in TRAIL_PROFILES:
                raise UntrustedRequest()
            if type(body.get('request_version')) is not int or body != dict(request_version=2, run_id=body['run_id'],
                            profile=profile, profile_sha256=TRAIL_PROFILES[profile]):
                raise UntrustedRequest()
            workflow_sha = self.config.get('APPROVED_TRAIL_WORKFLOW_SHA', '')
            workflow_path = '.github/workflows/trail-supply.yml'
        if not re.fullmatch('[0-9a-f]{40}', workflow_sha):
            raise UntrustedRequest()
        base = 'https://api.github.com/repos/' + self.repo
        repo = self.call(base, github=True)
        if (repo.get('full_name') != self.repo or repo.get('visibility') != 'public' or
                repo.get('owner', {}).get('login') != owner or repo.get('owner', {}).get('type') != 'User' or
                repo.get('default_branch') != 'main' or repo.get('has_pull_requests') is not True or
                repo.get('pull_request_creation_policy') != 'collaborators_only'):
            raise UntrustedRequest()
        approval = self.call(base + '/actions/permissions/fork-pr-contributor-approval', github=True)
        if approval.get('approval_policy') != 'all_external_contributors':
            raise UntrustedRequest()
        collaborators = self.call(base + '/collaborators?affiliation=all&per_page=100', github=True)
        invitations = self.call(base + '/invitations?per_page=100', github=True)
        if (not isinstance(collaborators, list) or len(collaborators) != 1 or
                collaborators[0].get('login') != owner or not collaborators[0].get('permissions', {}).get('admin') or
                invitations != []):
            raise UntrustedRequest()
        run = self.call(base + '/actions/runs/' + str(body['run_id']), github=True)
        main = self.call(base + '/branches/main', github=True)
        if (run.get('id') != body['run_id'] or run.get('event') != 'workflow_dispatch' or
                not re.fullmatch('[0-9a-f]{40}', run.get('head_sha', '')) or
                run.get('run_attempt') != 1 or run.get('status') != 'in_progress' or
                run.get('actor', {}).get('login') != owner or run.get('triggering_actor', {}).get('login') != owner or
                run.get('repository', {}).get('full_name') != self.repo or
                run.get('head_repository', {}).get('full_name') != self.repo or
                run.get('path') != workflow_path or run.get('head_branch') != 'main' or
                run.get('head_sha') != workflow_sha or
                run.get('head_sha') != main.get('commit', {}).get('sha')):
            raise UntrustedRequest()

    def claim_run(self, run_id):
        # One fresh owner dispatch, one attempt; receipts contain no credentials.
        name = urllib.parse.quote(self.prefix + '/requests/' + str(run_id) + '.json', safe='')
        try:
            self.call(f'https://storage.googleapis.com/upload/storage/v1/b/{self.bucket}/o?uploadType=media&ifGenerationMatch=0&name={name}',
                      'POST', {'run_id': run_id})
        except urllib.error.HTTPError as error:
            if error.code == 412:
                raise Busy() from None
            raise

    def status(self):
        try:
            data = self.call(f'https://compute.googleapis.com/compute/v1/projects/{self.project}/zones/{self.zone}/instances/{self.name}')
            return data['status']
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            raise

    def registration_tokens(self):
        base = 'https://api.github.com/repos/' + self.repo + '/actions/runners'
        # Stale offline registrations from startup/VM failure must not conflict.
        for page in range(1, 101):
            runners = self.call(base + f'?per_page=100&page={page}', github=True)['runners']
            for runner in runners:
                if runner['name'] == 'gce-runner-' + self.config['TF_VAR_environment']:
                    if runner['busy'] or runner['status'] != 'offline':
                        raise Busy()
                    self.call(base + '/' + str(runner['id']), 'DELETE', github=True)
            if len(runners) < 100:
                break
        else:
            raise RuntimeError('runner inventory exceeded limit')
        return (self.call(base + '/registration-token', 'POST', {}, github=True)['token'],
                self.call(base + '/remove-token', 'POST', {}, github=True)['token'])


class Terraform:
    directory = Path('/workspace/terraform/runner')

    def provision(self, config, cloud, tokens):
        prefix = config['RUNNER_STATE_PREFIX']
        if prefix != 'runner/' + config['TF_VAR_environment']:
            raise RuntimeError('invalid runner state prefix')
        allowed = ['project_id', 'region', 'zone', 'environment', 'service_account_email',
                   'subnetwork', 'github_org', 'github_repo']
        env = {k: os.environ[k] for k in ('PATH', 'HOME', 'TMPDIR', 'SSL_CERT_FILE') if k in os.environ}
        env |= {'TF_VAR_' + k: config['TF_VAR_' + k] for k in allowed}
        env |= {'TF_IN_AUTOMATION': 'true', 'TF_INPUT': 'false',
            'GOOGLE_OAUTH_ACCESS_TOKEN': cloud.access_token(),
            'TF_VAR_registration_token': tokens[0], 'TF_VAR_removal_token': tokens[1]}
        deadline = min(time.monotonic() + 780, getattr(cloud, 'deadline', float('inf')))
        commands = [
            ['terraform', 'init', '-input=false', '-reconfigure',
             '-backend-config=bucket=' + config['RUNNER_STATE_BUCKET'], '-backend-config=prefix=' + prefix],
            ['terraform', 'apply', '-input=false', '-auto-approve', '-lock-timeout=30s',
             '-replace=google_compute_instance.runner'],
        ]
        for command in commands:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError('provisioning deadline expired')
            # Never log provider output: even an error can include startup metadata.
            with subprocess.Popen(command, cwd=self.directory, env=env,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True) as process:
                try:
                    code = process.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait()
                    raise
                if code:
                    raise RuntimeError('runner Terraform failed')


def create_app(config=None, cloud=None, terraform=None):
    config = dict(os.environ if config is None else config)
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 1024
    terraform = terraform or Terraform()

    @app.get('/')
    def health():
        return jsonify(status='alive')

    @app.post('/run')
    def run():
        expected = config.get('GITHUB_CONTROLLER_TOKEN', '')
        supplied = request.headers.get('X-Controller-Token', '')
        if not expected.strip() or not supplied.strip() or not hmac.compare_digest(
                expected.encode(), supplied.encode()):
            return jsonify(error='unauthorized'), 401
        if config.get('TRUSTED_WORKFLOWS_APPROVED') != 'true':
            return jsonify(error='trusted workflow isolation is not approved'), 503
        generation = None
        client = cloud
        try:
            if not config.get('GITHUB_PAT', '').strip():
                raise RuntimeError('missing runner credential')
            for name in ('project_id', 'region', 'zone', 'environment', 'github_org', 'github_repo'):
                if not re.fullmatch(r'[A-Za-z0-9_.-]+', config['TF_VAR_' + name]):
                    raise RuntimeError('invalid runtime context')
            if config['PROJECT_ID'] != config['TF_VAR_project_id']:
                raise RuntimeError('project mismatch')
            if config['RUNNER_STATE_PREFIX'] != 'runner/' + config['TF_VAR_environment']:
                raise RuntimeError('state mismatch')
            client = client or Cloud(config)
            body = request.get_json(silent=True)
            client.validate_request(body)
            generation = client.acquire()
            if client.status() not in (None, 'TERMINATED'):
                raise Busy()
            client.claim_run(body['run_id'])
            tokens = client.registration_tokens()
            terraform.provision(config, client, tokens)
            return jsonify(status='runner provisioned'), 200
        except Busy:
            return jsonify(error='runner capacity is busy; do not retry automatically'), 409
        except UntrustedRequest:
            return jsonify(error='owner execution policy rejected request'), 403
        except (subprocess.TimeoutExpired, TimeoutError):
            return jsonify(error='provisioning timed out; inspect runner state before retry'), 504
        except Exception:
            # No exception text/tracebacks: may contain auth headers or metadata.
            app.logger.error('runner provisioning failed; inspect state with operator identity')
            return jsonify(error='runner provisioning failed'), 500
        finally:
            if generation is not None:
                try:
                    client.release(generation)
                except Exception:
                    app.logger.error('request lease release failed; operator reconciliation required')

    return app


app = create_app()
