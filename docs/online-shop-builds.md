# Online Shop build producer

> The request/build workflow jobs are currently quarantined while owner-only
> platform execution is reviewed. The integration implementation and contracts
> below are retained; this document does not imply that the legacy jobs are enabled.

The producer extends the existing manual runner request -> Cloud Run controller ->
GCE ephemeral runner -> Docker Hub path. AML owns inventory, Dockerfiles, input
validation and planning. The sample still builds `application/` and publishes
`ci-artifact:latest`; Online Shop never uses `latest`.

## Prerequisites and trust

Use the configured controller and runner infrastructure, existing Actions secrets
`CLOUD_RUN_CONTROLLER_URL`, `CLOUD_RUN_TOKEN`, `DOCKERHUB_USERNAME` and
`DOCKERHUB_TOKEN`, and Docker Hub push permission for the selected existing
repositories. Public Docker Hub pull/token endpoints must be reachable. Runner
requires Python 3.10+, Git and Docker with Linux/amd64 support. The updated startup
template installs Python, bounds the guest runner to 70 minutes and removes its
registration on EXIT before deleting the VM. The auto-delete boot disk and
5400-second GCE DELETE deadline bound residual capacity. The controller uses
runner-only Terraform with forced replacement, fresh short-lived registration
and removal tokens, and no persistent stopped-VM restart path. The deployed
image/template still requires review before any newly authorized live execution.
See [Trail Supply builds](trail-supply-builds.md) for the separate reviewed
frontend profile; it does not enable the legacy jobs below.

Dispatch only reviewed requests from the default branch. The selected AML
revision's Python planner and Dockerfiles execute code; a commit hash establishes
identity, not trustworthiness. Source repository and workload are fixed to
`https://github.com/DimitryZH/application-modernization-lab` and
`workloads/online-shop`. No source inventory is duplicated in this repository.

## Dispatch and handoff

After this change reaches the default branch through normal review:

```bash
gh workflow run request-runner.yml --ref main \
  -f build_kind=online-shop \
  -f source_revision=87c39c498ebf4b7f9b7347f7b317aae27a0630f3 \
  -f components=frontend -f platform=linux/amd64 -f build_arguments='[]'
```

For another build, change the full lowercase SHA and explicit space-separated
component IDs. Optional arguments are a JSON string array, e.g.
`["frontend.SKAFFOLD_GO_GCFLAGS=all=-N -l"]`. Argument values retain spaces;
the executor uses subprocess argument vectors without shell evaluation. AML
validates allowed names/values and unknown/duplicate selections. `SOURCE_REVISION`
must equal the selected SHA. Leave AML fields empty and choose `sample` for the
original sample. Do not select all eleven components for issue #1 validation.

Validation and upstream planning occur on a hosted runner before requesting
capacity. The immutable upload-artifact v4 artifact
`build-request-<request-run-id>-<request-attempt>` carries `request.json` and the
plan. The consumer downloads that exact name from the triggering run ID, never
the latest run. A hosted gate checks repository, workflow path, dispatch event,
success, default branch, SHA, run ID and attempt before scheduling the ephemeral
job. It forwards the validated data in an artifact bound to the current build run
and attempt. The ephemeral job repeats correlation checks and recomputes the
plan, contract hash and destinations from the selected AML revision.

Missing artifacts or previous-attempt/mismatched envelopes fail closed. A shared
policy computes artifact names in the actual request, handoff and build jobs.
Only attempt 1 of a fresh request and its original consumer execution is supported;
there is no fallback to another attempt. The hosted request policy reads Actions
run metadata with `actions: read` and rejects visible active request/build runs.
Read failures also fail closed. This is an overlap preflight, not an atomic lock:
API visibility delays and the request-to-consumer transition leave a race window.
Operators must serialize the entire chain and independently observe VM cleanup.
Overlapping capacity is unsupported; run-bound artifact lookup and envelope checks
still prevent cross-request input consumption. No capacity scheduler is added.

## Retry policy and recovery

| Execution mode | Supported behavior |
| --- | --- |
| Fresh manual dispatch after failure | Supported request flow with new run ID, new artifacts and new publication identity, subject to capacity/startup prerequisites above |
| Request workflow rerun (all/failed/specific jobs) | Fails on hosted request job before artifacts, planner or controller call |
| Full consumer workflow rerun | Fails in hosted handoff before downloading any request artifact; self-hosted build is not scheduled |
| Failed-jobs or specific build-job rerun | `runs-on` routes attempt > 1 to `ubuntu-latest`; the first policy step after checkout fails before artifacts, Docker credentials or build |
| Overlapping request chains | Visible overlap fails hosted preflight; operators must also prevent the visibility/transition race by serial dispatch |

The build job has its own routing and policy because rerunning only that job can
reuse a successful handoff from attempt 1. It never requests a nonexistent
`validated-request-<build-id>-2` or waits for a second ephemeral runner. Reruns are
explicitly rejected rather than claimed to provide runner capacity. These controls
apply to executions using the corrected workflow revision; reruns of older
workflow revisions retain their older behavior and should be cancelled.
See GitHub's [rerun semantics](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs).

Recovery steps:

1. Preserve the failed run's diagnostics and any published tags; do not overwrite
   them. A post-push identity failure can leave an image without a success result.
2. Wait for the original chain to finish, confirm runner deregistration and
   separately VM `TERMINATED`/shutdown observations. Resolve any orphan capacity
   through the normal authorized operations process.
3. Have the platform operator restore/verify the create/start and clean startup
   prerequisites above. In particular, do not treat a stopped VM plus successful
   Terraform apply as renewed capacity. If this remains unresolved, do not dispatch.
4. Use the manual dispatch command above again with the same explicit AML SHA,
   component and arguments. This creates a new request run at attempt 1, invokes
   the existing controller flow again and creates a new consumer run at attempt 1.
   Capture both new identities; no old request artifacts or publication tags are reused.

GitHub's [workflow_run documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_run)
specifies default-branch workflow execution and default-branch HEAD for
`GITHUB_SHA`. Dispatch inputs are not automatically propagated. Consequently
branch-only testing cannot validate this new chain: do not merge or check out
unreviewed request code in the privileged consumer to bypass that behavior.
Each request/build reference records the actual `GITHUB_SHA` tooling revision,
`GITHUB_WORKFLOW_SHA` workflow revision, workflow ref, run URL/ID and attempt.
Those revisions are independent of the AML source SHA. Consumer checkout is
explicitly pinned to its own `github.sha`, not the request head or mutable main.

## Source, publication and verification

Each phase uses a new isolated detached checkout with `core.autocrlf=false`.
Every tracked workload file, including planner/contract/mapping, must equal its
Git blob bytes; ignored/untracked artifacts and nonregular workload files fail.
The same-revision planner supplies contexts, Dockerfiles, arguments, preparation
and input hashes. Paths are workload-relative; COPY inputs are context-relative.
Consumed bytes and Dockerfile hashes are checked again. No ordinary host code
generation occurs; a null target omits Docker's target option. Plans/logs/results
live outside source and build contexts.

Destinations come from `images.lock.json` at the requested revision and must be
under `docker.io/dmitryzhuravlev/online-shop-*`. Frontend resolves to
`docker.io/dmitryzhuravlev/online-shop-frontend`. Historical mapping digests are
not reused as evidence for these builds.

Tags use `sha-<full-source-sha>-q<request-id>a<request-attempt>-b<build-id>a<build-attempt>`.
Before building, an authenticated public registry read checks that the identity
is unused. Only HTTP 404 counts as absent; auth/rate-limit/network failures stop
publication. An existing tag fails instead of being replaced. Unique Actions
run/attempt identities prevent concurrent producer collisions. Docker Hub does
not provide compare-and-set tag publication here: out-of-band writers with push
access must not race these reserved tags. Registry-side immutable tag policies
can further restrict those writers.

Buildx writes `--metadata-file` outside the source/build contexts and exports
one OCI-compatible Docker archive through the existing container builder.
The producer hashes its manifest/config/layer blobs, binds the manifest to
`containerimage.digest`, checks the Docker load entry/tag and platform/revision,
then loads that exact archive. Its inspected config/platform/rootfs must match
the verified config. Classic config IDs and descriptor-backed single-manifest
containerd IDs are accepted only against their respective verified digests. Optional `containerimage.config.digest` must agree when present;
missing manifest identity, invalid metadata or a changed local image fails before
push. Temporary archives are not uploaded as artifacts. Multi-image/index output
is unsupported. See the [export contract](trail-supply-builds.md#publication-and-metadata).

After push, the producer hashes raw registry manifest bytes and checks
`Docker-Content-Digest`, retrieves the manifest by digest, pulls the image by that
digest and inspects Linux/amd64 and the full OCI revision label. Only single image
manifests are supported; unexpected indexes fail verification. It requires the
strict equality `verified exported config digest == published manifest config digest`,
and hashes raw registry config bytes against the exported bytes. Loaded and pulled
`.Id` values are checked separately against the export and registry identities:
each must be either the verified config digest or its matching single manifest
digest with a consistent `Descriptor`. Both inspect results must match the full
verified config, platform and ordered rootfs diff IDs. Different published config
with the same source label/platform still fails. `localImageId` and additive
`pulledImageId` retain actual store IDs; `configDigest` retains the config hash.
No success record is emitted before all these checks pass. Identity failures
retain `failure.json`, Buildx metadata and any Docker logs for diagnosis.

## Build-result v1 and evidence

`ci/online_shop.py` writes one `<component>.result.json` per verified publication:

| Field | Meaning |
| --- | --- |
| `buildResultVersion`, `status`, `componentId` | `1`, `published-and-verified`, explicit component ID |
| `sourceRepository`, `sourceRevision`, `workloadPath` | Fixed AML source identity and full selected SHA |
| `contract` | Version, repository-relative path and SHA-256 of raw contract bytes |
| `planSha256` | SHA-256 of UTF-8 `json.dumps(plan, sort_keys=True, indent=2) + '\n'` |
| `buildContext`, `dockerfile`, `target`, `effectiveArguments`, `platform` | Effective plan settings, workload-relative paths |
| `request`, `build` | CI repository, run ID/URL, attempt, tooling revision, workflow revision/ref |
| `image` | Repository, tag, verified registry `manifestDigest`, `indexDigest: null`, local image/config IDs |

Results are producer metadata, not release approval, signatures or cryptographically
verified provenance. Mutable base tags, OS/package repositories and incomplete
dependency locking remain upstream limitations. Docker layer/compiler caches are
allowed; byte-identical or fully locked reproducibility is not claimed.

`online-shop-evidence-<build-id>-<attempt>` retains the plan, successful component
results, Buildx metadata and Docker logs for 90 days. A caught failure writes a separate
`failure.json`; earlier verified components in a multi-selection remain valid,
but no failed component gets a success result. Failed push/verification may leave
a tag in the registry without a success record. Keep it for diagnosis; recover
with a fresh manual request after cleanup/capacity checks, rather than deleting or
overwriting it. Request artifacts expire after 30 days; rerunning old jobs is
unsupported regardless of artifact retention.

Copy the actual sanitized request, plan and result files into a new
`docs/evidence/issue-1/<build-id>-<attempt>/` record through a focused reviewed
commit after live validation. Include run URLs, actual executed CI SHAs, cleanup
observations with UTC times and limitations. Review raw logs before publishing;
exclude credentials, controller endpoints and private infrastructure identifiers.
The initial durable pending record is `docs/evidence/issue-1/status.json`.

## Live validation and cleanup

1. After normal review/merge, confirm the default-branch correction revision.
   The legacy jobs remain quarantined and are not authorized by the separate
   Trail Supply profile. Review controller authorization and the exact deployed
   image/template before enabling any legacy path; do not dispatch the command
   above while those prerequisites remain unmet.
2. Capture the request URL/attempt and the resulting build URL/attempt. Download
   their exact artifacts. Verify metadata identity against run details and
   independently pull `repository@manifestDigest`; inspect platform/revision and
   confirm its image ID against the verified config digest or descriptor-backed
   registry manifest digest. Compare raw export/registry config bytes and hashes;
   inspect full config, platform and rootfs chain. Record actual loaded and pulled
   IDs separately from the config and registry manifest digests.
3. Observe runner deregistration via GitHub Actions runner settings/API. Separately
   confirm VM and auto-delete disk absence and ephemeral IP release using
   authorized GCP access. Record sanitized timestamps/observations; Actions
   success alone does not establish cleanup. A stopped VM is not clean capacity.
4. If the consumer gate rejects a handoff or capacity never registers, inspect
   restricted controller/serial logs. The updated startup script bounds orphan
   lifetime; forced termination may rely on the absolute GCE DELETE deadline.
   Cancellation, forced termination or loss of the runner can interrupt artifact
   upload; inspect registry state before retrying and record the gap.
5. Commit sanitized durable evidence and explicitly reassess each live acceptance
   item. Keep the issue open until publication, retrieval and cleanup are verified.

Offline tests: install `tests/requirements.txt`, then run
`python -m unittest discover -s tests -v`. They fake Docker, registry, GitHub
metadata/artifacts and controller capacity, and use disposable local Git
repositories. Workflow tests read the actual YAML, execute the production policy,
request and validation CLI, and check routing, artifact names, rejection ordering,
cross-request isolation and fresh-dispatch recovery with restored capacity.
They do not prove deployed lifecycle behavior or provide new live publication
evidence. Run actionlint and `git diff --check` too.
