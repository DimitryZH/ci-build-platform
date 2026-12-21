# Trail Supply frontend producer

Related to [issue #3](https://github.com/DimitryZH/ci-build-platform/issues/3).
The accepted frontend slice has two verified live cycles and coverage remains
partial 1/11. The [all-component extension and operator scenario](trail-supply-publication.md)
adds explicit selections and versioned aggregation on the same singleton path;
its broader live acceptance remains pending. Execution remains disabled.
Legacy Online Shop workflows stay quarantined;
their publication history does not establish Trail Supply artifact identity.
The [offline status record](evidence/issue-3/status.json) contains validation
results and explicit pending live gates, not a publication index.

## Reviewed profile

The controller image and producer retain the accepted
[`trail-profile.json`](../cloudrun-controller/app/trail-profile.json), unchanged,
and additionally support the reviewed
[`trail-components-profile.json`](../cloudrun-controller/app/trail-components-profile.json).
Changing its source, contract, selection or destinations requires code review
and a new controller image. Dispatch accepts a profile, explicit review and contract-based component selection
for the components profile; never an arbitrary repository, path, revision, build
argument or destination. The frontend profile keeps its fixed selection.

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

The producer exports the single-platform build once with
`--output type=docker,dest=<temporary archive>` using the existing container
builder. Before loading, it verifies the OCI-compatible archive: the Buildx
manifest digest, manifest/config/layer blob hashes and sizes, one image,
expected tag, platform and source revision. It then loads that exact archive
and validates the inspected platform, complete config and ordered rootfs diff IDs
against the verified config. A classic store reports the config digest as `.Id`;
the observed containerd store reports the single manifest digest instead. The
latter requires a matching image `Descriptor` digest/media type; unrelated IDs,
index descriptors and descriptor mismatches fail closed. The
`containerimage.config.digest` metadata field is optional; if present it must
be valid and equal the exported config. Missing manifest identity or any
mismatch fails before load/push. No digest is inferred from a local tag alone.

The push path still hashes raw registry manifest bytes, verifies the published
config digest, retrieves by manifest digest, pulls the immutable reference and
checks platform, full config, rootfs chain and the store-specific image ID against
the published manifest/config. Raw registry config bytes are hashed and must equal
the verified exported config bytes. Exported and registry manifest digests can
differ; the loaded ID is checked against the export, the pulled ID against the
registry manifest. No arbitrary ID or historical digest is accepted.

The archive stays outside source contexts and evidence uploads and is removed
after load/identity verification or failure. It temporarily needs one additional
image archive's disk space; retain the existing disk/deadline bounds and measure
larger selections before enabling them. Small raw export manifest/config JSON
files are retained, so their actual byte hashes can be rechecked.

`trail-supply-evidence-<run-id>-1` retains:

- `request.json`, `plan.json`, `full-plan.json` and raw `source-release.json`;
- `frontend.result.json` with existing build-result v1 meanings and additive
  profile, source version, handoff revision, full-plan hash and `buildOutput`
  manifest/config digests plus retained JSON filenames. `image.configDigest` is
  always the verified config hash; `localImageId` records the loaded `.Id` and
  additive `pulledImageId` records the immutable pull `.Id`. These store IDs may
  be manifest digests and need not equal each other or `configDigest`;
- Buildx metadata, raw `<component>.export-manifest.json` and
  `<component>.export-config.json`, and Docker operation logs;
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

The first [live frontend attempt](https://github.com/DimitryZH/ci-build-platform/actions/runs/50351893343)
failed before push because OCI-export metadata omitted the required config digest.
PR #8 added archive verification. The second [attempt 50386972197](https://github.com/DimitryZH/ci-build-platform/actions/runs/50386972197),
on `dc52656`, verified the export and loaded it, then failed before push because
containerd's inspected `.Id` was the manifest digest rather than the config hash.
Both attempts cleaned up automatically and returned the gate to false; the
repository remained empty. See [sanitized failure evidence](evidence/issue-3/50386972197-1/status.json).
The store-aware correction was accepted in [run 50408381980](https://github.com/DimitryZH/ci-build-platform/actions/runs/50408381980):
frontend publication, independent raw manifest/config checks, immutable pull and
automatic cleanup passed; the gate returned to false. Its index remains partial,
1/11, complete=false. See [publication evidence](evidence/issue-3/50408381980-1/status.json).

The later [run 50676310478](https://github.com/DimitryZH/ci-build-platform/actions/runs/50676310478)
failed in hosted source checks before capacity or publication. The only original
diagnostic is `CalledProcessError`; neither the failing Git command nor stderr
was retained, so the root cause cannot be established retrospectively. GCP
preflight and gate-on/off applies succeeded. See [failure evidence](evidence/issue-3/50676310478-1/status.json).

A later new dispatch [50694286565](https://github.com/DimitryZH/ci-build-platform/actions/runs/50694286565)
on `5e4d56f` passed the frontend path on another fresh runner/VM/disk, independently
verified its registry digest/config and cleaned up automatically. Both cycles are
retained in the [sanitized evidence bundle](evidence/issue-3/README.md), each with
partial frontend-only index (1/11), final gate=false and canonical Terraform no-op.
The successful request skipped the Git-failure artifact branch; its deliberate
live acceptance remains pending and the older failure's cause remains unknown.

Git failures now report an allowlisted stage, numeric exit code (null if Git could
not start) and fixed category
(dns, tls, authentication, missing-ref, transport, local-repository, unclassified,
or process-unavailable). Stage labels distinguish source setup/fetch/checkout,
release tag/handoff reads and full/selection planner Git failures. Categories are
hints derived from bounded stderr matching, not proof of root cause. Commands,
URLs, paths, refs, stdout, stderr, environment and credentials are never copied
into the diagnostic. Unknown messages remain unclassified. No automatic retry,
login, TLS bypass or identity-policy change is introduced.

Classification examines at most 16384 stderr bytes: short messages in full, or
separate first/last 8192-byte windows. It never joins an omitted middle into a
synthetic marker. Explicit HTTP 429/5xx, recognized RPC/HTTP2/incomplete-pack forms
map to transport; explicit ENOSPC/quota/read-only filesystem errors map to
local-repository before secondary pack/transport symptoms. Ambiguous HTTP 4xx and
unknown messages remain unclassified. The fixed categories and artifact schema
are unchanged; no subprocess-controlled text is exported.

Cartservice [run 50904854786](https://github.com/DimitryZH/ci-build-platform/actions/runs/50904854786)
on `0d0fccf` failed before capacity at handoff-fetch, exit 128, category
unclassified. The safe failure artifact was retained; capacity and build were
skipped. Memory-budget/build/push acceptance was not exercised, no cartservice
image was published, and gate=false/Ready/canonical no-op were restored. Later
local fetch reproductions succeeded; the historical raw stderr was not retained,
so the exact cause remains unknown. The expanded classification has offline
regression coverage only and does not establish that this failure is fixed.

Hosted request Git failures retain only `failure.json` as
`trail-supply-request-failure-<run-id>-1` for 30 days. It contains fixed diagnostic
metadata, not a valid request/controller payload. The separate upload uses
`failure()`; normal request upload, controller capacity request and build remain
blocked by the failed request. Build-side failures retain the same safe Git fields
through the existing evidence path. The failure artifact is not a success record.
Review current-main workflow pins before any separately authorized dispatch.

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
