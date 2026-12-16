#!/bin/bash
set -euo pipefail
# Terraform provides only short-lived registration/removal tokens, never a PAT.
REGISTRATION_TOKEN='${registration_token}'
REMOVAL_TOKEN='${removal_token}'
GITHUB_ORG='${github_org}'
GITHUB_REPO='${github_repo}'
RUNNER_NAME='${runner_name}'
RUNNER_VERSION='2.338.2'
RUNNER_SHA256='baebf204307bac6193480852732f0aba2ae97b6c5597c244f4d5558390147c40'
RUNNER_DIR=/opt/github-runner
MD=http://metadata.google.internal/computeMetadata/v1

metadata() { curl --silent --show-error --fail --max-time 10 -H 'Metadata-Flavor: Google' "$MD/$1"; }
cleanup() {
  trap - EXIT
  set +e
  if [ -f "$RUNNER_DIR/.runner" ]; then
    cd "$RUNNER_DIR"
    timeout 30s runuser -u ci-runner -- ./config.sh remove --unattended --token "$REMOVAL_TOKEN" >/dev/null 2>&1
  fi
  # The runner SA can delete only this named VM. Boot disk has auto_delete=true.
  PROJECT=$(metadata project/project-id)
  ZONE=$(metadata instance/zone)
  ZONE=$(basename "$ZONE")
  NAME=$(metadata instance/name)
  ACCESS_TOKEN=$(metadata instance/service-accounts/default/token | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
  curl --silent --fail --max-time 30 --retry 2 -X DELETE \
    -H "Authorization: Bearer $ACCESS_TOKEN" \
    "https://compute.googleapis.com/compute/v1/projects/$PROJECT/zones/$ZONE/instances/$NAME" >/dev/null 2>&1
  # Do not stop on deletion failure: GCE's 90m DELETE deadline is the backstop.
  # A guest shutdown would clear the deadline and leave a billable disk behind.
  unset ACCESS_TOKEN REGISTRATION_TOKEN REMOVAL_TOKEN
}
trap cleanup EXIT

export DEBIAN_FRONTEND=noninteractive
timeout 180s apt-get update -o Acquire::Retries=2 -o Acquire::http::Timeout=30
timeout 600s apt-get install -y curl ca-certificates git python3 docker.io \
  jq libatomic1 libicu70 libssl3 zlib1g
id ci-runner >/dev/null 2>&1 || useradd --create-home --shell /bin/bash ci-runner
usermod -aG docker ci-runner
systemctl enable --now docker
mkdir -p "$RUNNER_DIR"
cd "$RUNNER_DIR"
curl --silent --show-error --fail --location --retry 2 --max-time 180 \
  "https://github.com/actions/runner/releases/download/v$RUNNER_VERSION/actions-runner-linux-x64-$RUNNER_VERSION.tar.gz" \
  -o actions-runner.tar.gz
printf '%s  actions-runner.tar.gz\n' "$RUNNER_SHA256" | sha256sum --check --status
tar xzf actions-runner.tar.gz
rm actions-runner.tar.gz
chown -R ci-runner:ci-runner "$RUNNER_DIR"
timeout 120s runuser -u ci-runner -- ./config.sh \
  --url "https://github.com/$GITHUB_ORG/$GITHUB_REPO" \
  --token "$REGISTRATION_TOKEN" --name "$RUNNER_NAME" \
  --labels gce,ephemeral --unattended --ephemeral --disableupdate >/dev/null 2>&1
unset REGISTRATION_TOKEN
# One job only; no application credentials available before the assigned job.
timeout --signal=TERM --kill-after=30s 70m runuser -u ci-runner -- ./run.sh
