# Trail Supply frontend producer

Related to [issue #3](https://github.com/DimitryZH/ci-build-platform/issues/3).
This first slice selects exactly one component. Deployment, registry publication
and live acceptance remain pending. Legacy Online Shop workflows stay quarantined;
their publication history does not establish Trail Supply artifact identity.
The [offline status record](evidence/issue-3/status.json) contains validation
results and explicit pending live gates, not a publication index.

## Reviewed profile

The controller image and producer read the same
[`trail-profile.json`](../cloudrun-controller/app/trail-profile.json).
Changing its source, contract, selection or destinations requires code review
and a new controller image. Dispatch accepts a profile and explicit review
acknowledgement, never an arbitrary repository, path, revision or build argument.

| Identity | Selected value |
| --- | --- |
| Profile | `trail-supply-v1.0.0-frontend` |
| Source | `DimitryZH/application-modernization-lab`, `workloads/trail-supply` |
| Version/tag | `1.0.0`, `trail-supply/v1.0.0` |
| Source/planner revision | `e6a3be1aedebbca3573e7811bda8ceeb7f986c29` |
| Handoff/release-record revision | `b9f7f5ca943de284cc751441586aa8fb3a47fc99` |
| Component/platform | `frontend`, `linux/amd64` |
| Destination | `docker.io/dmitryzhuravlev/trail-supply-frontend` |

The annotated source tag must resolve to the selected SHA. The release record's
raw bytes and all-component canonical plan hash must match the reviewed profile.
The planner and contract come from the source SHA, not the later handoff revision.
The producer verifies the whole workload checkout against Git blobs, rejects
untracked/ignored files and nonregular inputs, and checks planner input hashes.
Plans use sorted-key, two-space-indented UTF-8 JSON plus one LF for hashing;
Windows stdout CRLF conversion must not change that identity.

The contract remains v1. Frontend uses `src/frontend` as context and
`src/frontend/Dockerfile`, final stage, no preparation, empty
`SKAFFOLD_GO_GCFLAGS` and exact source SHA `SOURCE_REVISION`. Buildx supplies
the Dockerfile cache mounts. Historical `images.lock.json` mappings remain
planner consistency inputs; they do not select publication destinations/digests.

## Authorization and workflow

`trail-supply.yml` is manual-only, owner-only, main-only and attempt-1-only.
The hosted request job validates review/context and active chains, materializes
the source and verifies tag/release/contract/full and selection plans before
accessing controller credentials. Request artifact names contain the exact run ID
and attempt. The build job consumes that same run's artifact, validates the exact
envelope and recomputes source/plan identity before registry login. Partial reruns
route to hosted capacity and fail policy before artifacts or registry credentials.
All actions are pinned by full commit SHA.

The controller accepts a strict v2 request containing run ID, profile ID and its
canonical SHA-256. It compares that identity with its own image-bundled allowlist,
then checks authoritative GitHub repository settings, sole owner collaborator,
no invitations, owner/triggering actor, active dispatch, main SHA and reviewed
workflow path/revision. Profile identity is independently pinned; the caller
cannot authorize another workload by supplying a different hash. The reviewed
workflow enforces the owner acknowledgement and fixed selection. Controller
authorization does not parse or trust arbitrary artifact-supplied source code.
The original smoke request schema and source pin remain separate.

`approved_trail_workflow_sha` defaults to empty, disabling this path even when
smoke is separately approved. `trusted_workflows_approved` defaults to false.
Neither review nor merge opens the deployed gate. No extra IAM permission,
secret, network service or scheduler is introduced.

Smoke and frontend share `platform-runner` workflow concurrency with cancellation
disabled. Frontend also rejects visible active smoke/legacy/integration chains.
Controller generation-protected lease, create-only run receipt and active-capacity
checks remain in place. The lease protects provisioning, not the entire build.
Operators must serialize dispatches and observe cleanup before another dispatch;
GitHub concurrency does not guarantee queue ordering or cleanup completion.

## Publication and metadata

The unique tag is `sha-<full-source-sha>-q<run-id>a1-b<run-id>a1`.
Request and build are separate jobs of the same run; both references retain
repository, run URL/ID, attempt and workflow/tooling revision. No `latest` or
version alias is written. An existing tag fails before building. Only registry
404 means absent; authorization, throttling and network errors fail closed.
The preflight is not a registry-enforced immutability policy against other writers.

The existing producer builds with `--load`, compares Buildx config digest to
the local image ID, pushes, hashes the returned manifest bytes, verifies its
config digest, retrieves by manifest digest, pulls that immutable reference and
checks platform, source label and image ID. Manifest digest and config/local ID
remain separate. No historical digest is reused.

`trail-supply-evidence-<run-id>-1` retains:

- `request.json`, `plan.json`, `full-plan.json` and raw `source-release.json`;
- `frontend.result.json` with existing build-result v1 meanings and additive
  profile, source version, handoff revision and full-plan hash;
- Buildx metadata and Docker operation logs;
- `publication-index.json` only after verified publication, or `failure.json`
  for caught failures.

`planSha256` in result v1 remains the **selection-plan** hash. The index records
separate full/selection plan paths/hashes, release-record path/hash, source and
handoff revisions, platform, producing references and result file hash/image
identity. Candidate ID is `trail-supply-1.0.0-candidate-<run-id>`, independent
of source version and image identity. Expected membership is all eleven source
components; published membership is frontend only. `status=partial` and
`complete=false` are mandatory for this slice.

Request artifacts expire after 30 days; evidence after 90 days. After separately
authorized live acceptance, retain actual sanitized plans/results/index and run
references in durable reviewed evidence. Never fabricate them from mocks.
Producer metadata is not a signature, cryptographic provenance or approved release.
Mutable base tags and external dependency repositories prevent byte-identical
image guarantees. Redis and downstream release composition/deployment are outside
this slice. Issue #1's original Online Shop publication acceptance remains pending;
new Trail Supply evidence must not be presented as its historical completion.

## Offline checks

Install `tests/requirements.txt` and the controller's Python requirements in an
isolated environment, then run:

```text
python -B -m unittest discover -s tests -v
actionlint
terraform fmt -check -recursive terraform
git diff --check
```

Tests mock cloud/registry operations and exercise actual policy/workflow wiring,
profile rejection, tag/record drift, artifact correlation and verified publication
failure paths. To additionally exercise the real pinned planner without network,
set `TRAIL_SUPPLY_SOURCE` to an isolated clean LF checkout at the source revision
with the source tag and handoff commit already fetched. No Docker build occurs.
Linux startup tests require the local controller image with network disabled:

```text
docker build -f cloudrun-controller/Dockerfile -t ci-controller-test .
docker run --rm --network none --entrypoint python -v "<repository>/tests:/workspace/tests:ro" ci-controller-test -B -m unittest discover -s /workspace/tests -p test_runner_startup.py -v
```

Run these shell tests before deployment; host-only skips do not prove cleanup.

## Deployment and bounded live acceptance

Follow the [deployment guide](deployment_guide.md) using isolated operator
credentials and canonical platform state. Deployment/publication/dispatch require
separate authorization; this document performs none of them.

1. Review the merged CI revision, profile, source planner/Dockerfile and action
   pins. Verify Docker Hub write scope for the exact new repository without
   printing credentials. Build/test a controller image and publish only with
   authorization; verify its Artifact Registry digest.
2. Keep gate=false. Review a platform plan selecting that controller digest and
   `approved_trail_workflow_sha` equal to the reviewed current main. Preserve
   the independent smoke workload pin, IAM, backend and runner template. Do not
   silently repin smoke's workflow: it also requires review of current main
   before smoke execution. Apply only the reviewed plan
   after authorization. Inspect the deployed profile/image and health.
3. Recheck no VM/disk/address/registration, no live locks or active runs. Only
   after separate live approval, prepare/review a gate-only change and dispatch
   exactly one frontend request with explicit review acknowledgement.
4. Observe fresh VM/disk/runner numeric IDs and actual startup/tool versions.
   The existing controller forces replacement through runner-only Terraform;
   it does not restart/reuse a stopped VM. Guest EXIT cleanup removes registration
   and deletes the VM; the boot disk auto-deletes and the ephemeral IP is released.
5. Verify actual push, manifest/config identity, digest pull, plans/results/index
   and executed revisions. Close the gate through the reviewed process. Observe
   deregistration and VM/disk/IP removal independently, plus absent live locks;
   Actions success alone is insufficient.
6. Stop on failure, cancellation or ambiguous controller timeout. No automatic
   retry. Preserve receipts/state and any actually published tag, record failure
   or partial evidence, inspect cleanup and registry before a fresh request.
   Forced termination may prevent upload/EXIT cleanup; use the 90-minute absolute
   GCE DELETE deadline as the backstop. Explain risks before manual residual cleanup.

Bounds remain: request 15 minutes, controller provisioning 780 seconds with
bounded cleanup and HTTP limit 810 seconds, build job 60 minutes, guest runner
70 minutes and VM absolute runtime 5400 seconds with DELETE. Review startup,
queue and build time together; never increase limits automatically after failure.
A subsequent separately authorized serial dispatch must demonstrate new capacity
after cleanup without integration-code changes. One frontend publication leaves
ten components and the complete publication index pending under issue #3.
