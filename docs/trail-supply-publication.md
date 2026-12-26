# Trail Supply selections and publication sets

## Cartservice memory budget

The cartservice producer uses a dedicated, temporary docker-container BuildKit
builder with a 3072 MiB memory limit and zero swap. The shared singleton runner
is configured as e2-standard-2 (2 vCPU, 8 GiB) for every profile, including Smoke,
frontend and adservice, not only cartservice. Its deployment requires the new
controller image described in the [8 GiB checklist](shared-runner-8g-deployment.md).
The existing budget still allows 768 MiB for guest/Docker/runner/verification and a
256 MiB emergency reserve; the additional 4096 MiB is unallocated nominal headroom,
not a higher BuildKit cap or a measured guest reserve. These host allowances are planning envelopes, not
memory reservations: host processes and image loading run outside BuildKit's cgroup.

After source/plan validation, immediately before builder creation, require Linux
`MemAvailable >= 3328 MiB`. Fail closed on missing accounting, insufficient memory,
unverifiable Docker/cgroup v2 limits, OOM events or cleanup errors. There is no
automatic resize, swap activation, retry or redispatch. The preflight is a snapshot;
it does not guarantee the guest reserve throughout the build. Avoid competing work.

Only cartservice changes builder. It explicitly selects its bounded builder for
the existing build command; frontend/adservice keep their accepted path. The
builder is removed before archive verification/load/push, including on build failure.
The existing raw archive/config/layer, loaded/pulled image and registry checks remain.
The 90-day evidence upload retains `cartservice.memory-budget.json`: host preflight,
verified limits, before/after memory events, kernel peak and cleanup outcome, with
failure records/logs on error. Pressure (`max`) is reported; any new `oom`/`oom_kill`
blocks publication. Missing final event counters remains a failed build, not a passed
budget. Optional `peakBytes` is null on older kernels without `memory.peak`; mandatory
limit verification and OOM counters are still required.

### Failed preflight measurements and compatibility

Cartservice [run 50947343291](https://github.com/DimitryZH/ci-build-platform/actions/runs/50947343291)
on `2c23e80` passed hosted and runner-side source checks, then failed memory
preflight before creating the dedicated bounded builder. Its v1 memory artifact
contains only configured 3072/768/256 MiB allocations, status=failed and
cleanup=not-created. **MemTotal and MemAvailable were not retained.** Neither OOM
events nor build peak/cap verification was exercised. Do not reconstruct a numeric
shortfall from the threshold, nominal VM RAM or historical local probes. The
predicate also combined missing/inconsistent accounting with low available memory.

The loss occurred because `preflight()` raised before returning, so assignment to
`hostBefore` never ran. Memory evidence is now `memoryBudgetVersion=2`. The producer
collects a non-throwing assessment for expected read/accounting failures, writes
the allowlisted evidence checkpoint, then enforces the admission result. Final
evidence adds cleanup outcome as before. The threshold remains 3328 MiB
(3489660928 bytes); BuildKit stays 3072 MiB (3221225472 bytes), swap=0.

| Field | Meaning |
| --- | --- |
| `hostBefore.totalBytes`, `hostBefore.availableBytes` | Actual parsed numeric values, or null when unavailable/invalid. Valid fields survive a missing/malformed partner. Duplicate fields are invalidated. Parsed but inconsistent totals are retained with a failed assessment. |
| `preflight.requiredAvailableBytes` | Fixed required threshold, including on read failure. |
| `preflight.status` | `passed` or `failed`; this is admission only, not a successful build or cap verification. |
| `preflight.reason` | Fixed allowlist: `sufficient-memory`, `insufficient-memory`, `missing-accounting`, `malformed-accounting`, `read-error`. |

Invalid units/numbers/duplicates/encoding and inconsistent accounting fail closed;
unreadable accounting records null measurements with read-error. No raw host dump,
command, path, ref, credential, header or exception text is exported. If evidence
cannot be written, fail before creating a builder; retention cannot be promised
for an unwritable artifact destination. On refusal there is no dedicated builder,
build, load or push, retry, host-cache clearing or resource adjustment. Earlier
setup-buildx may already have initialized its default builder; its memory usage
was not measured separately. Frontend/adservice paths are unchanged.

The existing artifact name and 90-day retention remain. Consumers must recognize
v2's preflight fields and nullable measurements; preserve original v1 artifacts
unchanged and treat their absent values as unknown. Successful v1 hostBefore
semantics, producing-run/source/plan/image identities and publication-index schemas
are unchanged. Unknown evidence versions must not be accepted as live budget PASS.

### Measurement-only execution and stop barrier

The existing `trail-supply.yml` has explicit `mode` choices `acceptance` (default)
and `measurement-only`. Measurement requires components profile, exactly
`components=cartservice`, reviewed=true, owner/main and attempt 1. Unknown modes,
frontend/other/multiple-component measurement selections and unreviewed contexts
fail before capacity. The same singleton concurrency/lease/replay controls apply.

A measurement dispatch selects only the `measure` runner job; `build` is selected
only for acceptance (including legacy omitted mode). The measurement job contains
no Docker Hub secret references, login action or publication step. Its CLI
`measure` operation revalidates the request against the actual event mode and run
identity and returns after `memory_budget.measure()`. It cannot call
`memory_budget.scope()` or `producer.publish()`; `build` explicitly rejects a
measurement dispatch and `measure` rejects acceptance. Artifact contents cannot
select a job or upgrade measurement to publication. No operator cancellation,
threshold override, cache clearing, resource change, retry or redispatch is a stop
barrier. The runner still executes one ephemeral job and uses the unchanged
startup/EXIT cleanup, workflow/guest deadlines and absolute VM DELETE fallback.

### Measurement phase and safe artifact

Snapshot phase is fixed as
`post-source-revalidation-and-buildx-docker-setup-before-dedicated-builder`: the
same logical pre-dedicated-builder position after the existing checkout/release/
contract/full-and-selection-plan revalidation and Buildx setup. To avoid image
pulls in this mode, the pinned setup-buildx action uses the built-in `docker`
driver. It does not create/bootstrap a separate default BuildKit container or
pull its tool image. Acceptance keeps its existing `docker-container` setup and
unchanged publication route. Buildx binary installation/inspection may occur;
application build/export/load/pull/push never occurs in measurement mode.

The measurement phase omits registry login, registry tag precheck and the
publisher's extra source-plan recomputation. These omissions and the absent
default BuildKit container change the pre-builder overhead/timing versus normal
acceptance. They are recorded as fixed metadata, not treated as an identical
baseline. No Docker Hub credentials are passed to the measurement job. Source
and plan identity checks still run before measurement; no image/publishing check
is represented as exercised. Default-container overhead and sustained guest
reserve remain unresolved, so a measurement PASS does not establish that normal
acceptance fits the runner or justify a lower threshold.

The 90-day `trail-supply-memory-measurement-<run-id>-1` artifact retains the checked
request/plans/release plus `cartservice.memory-measurement.json`:

- `memoryBudgetVersion=2`, `evidenceKind=measurement-only`, fixed component and
  `builderCreated=false`, cleanup=not-created. Configured budget constants remain
  3072/768/256 MiB; they are not enforced-cap/OOM/peak measurements in this mode.
- Same safe `hostBefore` actual/nullable values and `preflight` threshold/status/
  reason fields introduced in v2; required MemAvailable stays 3328 MiB.
- Fixed mode/phase, runId/attempt, tooling/workflow revision, configured driver
  comparison and false flags for registry login, publication precheck and default
  BuildKit container. No raw dumps, commands, paths, credentials or exception text.
- Root `status=passed` means valid accounting was obtained, even if the nested
  `preflight.status=failed` / reason=insufficient-memory. This never admits a build:
  the job ends structurally. Below-threshold actual values are retained unchanged.
  Missing/malformed/read-error accounting writes safe evidence and fails the job.
- Upload runs on success or failure after policy acceptance. A missing/upload-failed
  artifact is a blocker. Source/setup failures can leave only safe failure/request
  evidence; absent measurements must not be inferred. No result or publication
  index is generated; measurement artifacts cannot be aggregated as publications.

### Existing measurement mode (reference, not the next live step)

The measurement-only path remains available with the same mode binding, safe
artifact and stop barrier. A repeat measurement-only cycle is **not planned**.
The owner chose an 8 GiB shared singleton runner instead of further optimization
for 4 GiB. That controller rollout from exact main 843ebab and one full cartservice
acceptance in mode=acceptance have now passed; see the
[retained cycle](evidence/issue-3/51155762016-1/README.md) and the
[deployment and acceptance checklist](shared-runner-8g-deployment.md).

The previous measurement is historical evidence for its documented phase, not
8 GiB readiness or a substitute for ordinary guard/build/push/identity/cleanup
acceptance. No threshold reduction, swap/cache change, retry or scheduler is added.

This evidence update does not run a new measurement or acceptance cycle. Run 50947343291's build/push was
not run (unique tag returned registry 404); automatic cleanup and gate=false/Ready/
no-op were confirmed. Its failed dispatch index is partial 0/11, complete=false;
the accepted frontend+adservice aggregate at that point was partial 2/11, complete=false.
That historical failed cycle does not establish cartservice acceptance or release readiness.

Local cold probes with the unchanged pinned Dockerfile succeeded under this 3 GiB
builder cap without OOM, but reached the cap/page-cache pressure. They do not emulate
the whole E2 guest or prove live headroom. The public cartservice repository exists;
cartservice run 51155762016 subsequently passed normal memory/build/push/identity
and cleanup on the deployed shared 8 GiB runner. Its v2 record retains actual
MemAvailable 7070.45 MiB, peak at cap, one pressure max event and no OOM.
Any later acceptance requires current approval pins with gate=false and a fresh,
separately approved package; previous saved plans must not be reused.
Cartservice was retained at partial 3/11; checkoutservice is now verified and
aggregated as the fourth distinct component: partial 4/11, complete=false. No automatic per-run resizing is introduced.

Issue #3 owns frontend followed by all eleven source components. Actual retained
[frontend + adservice + cartservice + checkoutservice + currencyservice + emailservice + loadgenerator + paymentservice + productcatalogservice + recommendationservice + shippingservice coverage](evidence/issue-3/partial-frontend-adservice/README.md)
is **11/11, complete=true, missingComponents=[]**, from eleven original dispatch bundles. Frontend's two cycles still cover one component.
Bounded two-build concurrency remains separate mandatory v0.2.0 work.

## Authoritative membership and destinations

Membership and build inputs come from the source-revision AML
`workloads/trail-supply/build.contract.json` and its planner, verified against the
reviewed contract hash and full canonical plan hash in the existing profile.
There is no second executable component/input inventory. The table below records
that pinned contract's eleven source components; Redis remains external.

| Contract ID | Publication repository |
|---|---|
| `adservice` | `docker.io/dmitryzhuravlev/trail-supply-adservice` |
| `cartservice` | `docker.io/dmitryzhuravlev/trail-supply-cartservice` |
| `checkoutservice` | `docker.io/dmitryzhuravlev/trail-supply-checkoutservice` |
| `currencyservice` | `docker.io/dmitryzhuravlev/trail-supply-currencyservice` |
| `emailservice` | `docker.io/dmitryzhuravlev/trail-supply-emailservice` |
| `frontend` | `docker.io/dmitryzhuravlev/trail-supply-frontend` |
| `loadgenerator` | `docker.io/dmitryzhuravlev/trail-supply-loadgenerator` |
| `paymentservice` | `docker.io/dmitryzhuravlev/trail-supply-paymentservice` |
| `productcatalogservice` | `docker.io/dmitryzhuravlev/trail-supply-productcatalogservice` |
| `recommendationservice` | `docker.io/dmitryzhuravlev/trail-supply-recommendationservice` |
| `shippingservice` | `docker.io/dmitryzhuravlev/trail-supply-shippingservice` |

The components profile defines only the reviewed source policy and namespace
prefix. The producer derives the destination for each validated contract ID;
historical `online-shop-*` mapping digests never select these new images.

From an already verified checkout containing the pinned tag/handoff refs:

```text
python -B -m ci.trail_supply inventory --source <pinned-AML-checkout>
```

This read-only command verifies source bytes, release and plans, then prints the
contract-derived canonical order and destinations. It does not provision or publish.

## One existing workflow, two reviewed profiles

Use the existing manual-only `trail-supply.yml`. Owner/main/attempt-1 checks,
independent approval pin, singleton lease/state, replay protection, shared
`platform-runner` concurrency and cancellation=false are preserved. No matrix,
scheduler, parallel build or automatic retry/redispatch is introduced.

- `trail-supply-v1.0.0-frontend`: keep components empty; the exact accepted
  frontend selection, profile hash, request v2 and index v1 remain supported.
- `trail-supply-v1.0.0-components`: supply a nonempty space-separated explicit
  selection, for example `checkoutservice shippingservice`, and reviewed=true.
  Names are canonicalized, duplicates/wildcards/extra inputs rejected. Membership
  is checked against the pinned contract before capacity, then recomputed before
  registry login and publication. Arbitrary source, paths, platform, build args
  and destinations are not dispatch inputs.

Full-plan identity remains fixed. A selection is the exact component projection
of that verified full plan using its release build arguments; its canonical
selection-plan hash is computed and recorded per dispatch. Source checkout and
all input-byte checks, exported manifest/config/layer checks, store-aware loaded
and pulled IDs, raw registry manifest/config verification and immutable pull are
reused. The build loop is sequential and stops at the first failure.

Loaded/pulled Config comparison permits Docker to add only `Cmd=null`,
`OnBuild=null`, `User=""` and `Volumes=null` when those keys are absent from
the verified export config. Explicit export fields, other empty representations,
unknown fields and all other Config values remain exact. This comparison does
not rewrite retained bytes or relax raw manifest/config/layer hashes, source,
platform, descriptor or rootfs identity checks. The adservice regression comes
from a local cold resource probe; it is not components live acceptance.

Controller request wire v2 still contains only run ID and the image-bundled
profile ID/hash. The controller authorizes the pinned owner workflow and source
policy; that workflow validates the explicit contract selection before contacting
it. Arbitrary caller-supplied component lists are not accepted by the controller.
Acceptance artifacts keep requestVersion=3 for components and requestVersion=2
for frontend, with identical envelope fields whether mode=acceptance is explicit
or omitted. Measurement-only artifacts use requestVersion=4 and an explicit
mode=measurement-only. Runner validation rebuilds the entire envelope from the
actual dispatch mode, selection, source/plan and run/attempt/revisions; missing,
changed or cross-mode metadata is rejected. Request v4 is measurement-only, not a
new publication result/index schema. Existing retained frontend/adservice bundles
and profile hashes are unchanged.

The deployed controller already contains both profiles. The measurement mode alone required no controller image
update: no new source/capacity privilege or HTTP wire
field is introduced. Its pinned workflow implements the stricter measurement
path; controller HTTP payload remains exact wire v2. Both runtime approvals were
last verified at `debaa9308f78bb46060dd2597135397f6f0c402a` with gate=false
in shippingservice run 51973213629. The shared 8 GiB runner rollout required a new
controller image because it embeds runner Terraform; that verified image is
deployed at digest f23dcacdcc114d6e549d25f5d7eee194ce9f9c54cae3a596943624865e21efdf.
Adservice, cartservice, checkoutservice, currencyservice, emailservice, loadgenerator,
paymentservice, productcatalogservice, recommendationservice and shippingservice passed components-profile
publication cycles. Together with frontend, eleven original dispatch bundles provide
11/11, complete=true, missingComponents=[]. Image publication is complete; workload/runtime
acceptance, downstream deployment and two-build concurrency remain separate. See the
[completed rollout and protocol](shared-runner-8g-deployment.md).

## Metadata compatibility and identity

Per-component results keep buildResultVersion=1 and its selection-plan meaning.
New output adds `registryManifest` (path and raw-byte SHA-256) and retains
`<component>.registry-manifest.json`; the registry config must match the retained
export config bytes exactly. Existing accepted frontend results without this
additive field remain importable. If the older bundle includes independently
retained `registry-manifest.json`, it is checked; otherwise its previously verified
producer record is retained with registryManifestRetained=false. Intake still
requires independent registry revalidation, not trust in unsigned JSON alone.

Frontend index v1 keeps its original semantics. Components dispatches write
publicationIndexVersion=2, indexKind=dispatch, producerOutcome, actual requested
and published membership, per-result hashes and failure descriptors. Failure of
a later component preserves earlier verified results, marks the dispatch failed,
and emits a partial index plus per-component/global failure evidence. Unstarted
or unverified components have no successful result. An upload or index failure
cannot turn a failed job into success. A push followed by verification failure
may leave an unverified registry tag; preserve/reconcile it, never overwrite it
or fabricate a result.

Offline aggregation writes publicationIndexVersion=2, indexKind=publication-set.
Consumers must explicitly support v2; it is not a v1 candidate or an approved
release. It has no common request/build run. Each component preserves source,
profile, request/build run and attempt, tooling/workflow revision, image identity,
result path/hash and its own selection-plan path/hash. Source, version, contract,
handoff/release, platform and full-plan policy must agree across bundles; tooling
revisions may differ. The original result bytes and per-dispatch indexes are
copied into content-addressed bundle subdirectories. Relative references remain
resolvable without the original artifact download directory.

The index carries the complete `publicationSetIdentity` hash basis, so a consumer
can verify the set ID without importing CI policy code. Publication-set identity version 1 is:
`trail-supply-1.0.0-set-sha256-<hash>`. The hash uses canonical sorted-key,
two-space-indented UTF-8 JSON plus LF containing the reviewed repository,
workload/version/source, handoff/release/contract/full-plan hashes, platform,
destination prefix and sorted componentId/result-SHA256 pairs. Run identities
are included in the hashed original results. Input ordering or output location
does not change the ID; adding/replacing a result creates a different immutable
set. Select exactly one verified result per component. Even identical duplicate
components from two dispatches are rejected; operators choose the retained input
explicitly. Input bundles must have disjoint published membership; do not trim or
rewrite their original indexes to remove overlap. Choose nonoverlapping original
bundles, or obtain separate authorization for a fresh selection if necessary.
Never assign a common run to results from different dispatches.

## Offline aggregation

Use original dispatch evidence directories, not a previous aggregate as input.
The existing accepted frontend bundle can supply frontend; it need not be rebuilt
solely to populate a set. Never include both successful frontend cycles together,
since they overlap on the same component.

```text
python -B -m ci.trail_supply aggregate --bundle <frontend-bundle> --bundle <another-dispatch-bundle> --output <new-private-set-directory>
```

Add one `--bundle` per chosen original dispatch bundle. Partial output is explicit:
status=partial, complete=false, missingComponents listed. Add `--require-complete`
for final handoff: it fails without output unless all eleven distinct verified
components are present. Complete membership alone permits complete=true; it is
not proof of live full-workload acceptance or release approval.

Missing claimed files, hash mismatches, duplicate/unknown components, incompatible
sources/plans/profiles/destinations, failed results, invalid producing refs and
image identity mismatches fail closed. A successful dispatch must contain every
selected result; a failed batch may contribute earlier verified successes with
its failed producerOutcome preserved. Files are bounded, path-checked and copied
from an allowlist; output must be new and appears only after validation/copy.
Do not copy credentials, state, startup metadata or arbitrary logs into a handoff.

## Operator scenario after separate owner approvals

1. Start from the reviewed deployed baseline with gate=false. Verify deployed
   policy hashes, digest, both workflow pins, health, empty capacity/runs/locks
   and canonical no-op before each separately authorized cycle. New policy/image
   changes require their own review and deployment authorization.
2. Owner-confirm the public Docker Hub destinations for the exact selection; create any missing
   repositories only under separate authorization. Recheck existing Read/Write PAT pull/push grants per
   repository and Actions credentials without exposing values. Delete permission
   is unnecessary; do not create/rotate PATs or change IAM/secrets implicitly.
3. Derive order with inventory. Reuse one accepted frontend bundle if desired;
   run the remaining IDs in canonical contract order, **one component per fresh
   dispatch initially**. Larger explicit selections execute sequentially on one
   runner and require a measured combined disk/time budget first.
4. Check quota for one e2-standard-2 (2 vCPU/8 GiB), 30GB pd-standard and one ephemeral IPv4. Measure
   current free disk, Docker images/cache, peak build memory/CPU/time and largest
   export archive. Peak space must cover OS, build/cache layers and the temporary
   archive simultaneously, with reviewed headroom. Frontend fit does not prove
   Java/.NET/Node/Python fit. If unmeasured or insufficient, stop for a scoped
   resource/deadline proposal; do not increase resources/timeouts automatically.
5. For the approved selection, prepare/recheck a fresh false->true gate-only
   plan and checksum/drift; apply only after authorization. Verify Ready and
   actual gate=true. Save a one-shot dispatch receipt before POST, use main and
   attempt 1, identify the unique new run. The global gate also enables Smoke:
   do not run Smoke or another chain. Ambiguous POST means reconcile, not resend.
6. Observe request/source checks, runner registration and sequential build/push.
   Request <=15m, controller <=780s plus bounded cleanup, build <=60m after
   assignment, operator queue/start guard <=20m, guest <=70m and absolute VM
   DELETE <=5400s remain unchanged. Do not promise an all-eleven batch fits.
7. Retain exact-run request/evidence/failure artifacts and archive hashes. Verify
   per-result plans, raw manifests/config, source/platform, loaded/pulled IDs and
   immutable registry retrieval independently. Treat partial success as partial.
   On error do not rerun/redispatch or modify tags; close gate promptly and
   continue bounded cleanup observation. Failed source checks must not request
   capacity; missing failure artifacts are evidence gaps, not success.
8. Confirm runner deregistration, VM/disk absence, automatic delete identity,
   released IP and absent locks. Normal cleanup observation <=10m after terminal;
   fallback absolute DELETE is a failure/backstop, not normal-cleanup acceptance.
   Do not delete state/locks/receipts manually. Record named orphan blockers and
   seek separate scoped cleanup authorization if necessary.
9. Generate a fresh true->false gate-only plan from actual state, verify it and
   apply within the approved cycle. Verify gate=false, Ready/health/100% traffic,
   empty capacity and canonical no-op, regardless of build outcome. Do not reuse
   a stale baseline as rollback. Repeat only under the next explicit approval.
10. Aggregate only selected, retained successful component records. Before a
    complete handoff, rerun with --require-complete and independently revalidate
    all immutable registry references. Keep failed/intermediate evidence separate.

## Container Platform handoff

Deliver the immutable publicationSetId, v2 index and its SHA-256, original result
and selection/full-plan files with hashes, pinned source/handoff/release/contract,
producing references, exact repository@manifestDigest/config associations,
independent registry checks, cleanup/final-gate evidence and explicit limitations.
Include external-dependency policy separately: Redis has no result in this set.
Container Platform owns schema/profile intake, complete release composition,
external dependency validation and release approval. SRE owns deployment/runtime
acceptance. CI complete=true is never an approved deployable release or signed
provenance; no downstream implementation is performed here.

## Accepted checkoutservice slice

[Run 51185433841](evidence/issue-3/51185433841-1/README.md) passed one ordinary acceptance on c2e6a77 with exact pinned Go Dockerfile/context/source checks, build/push, raw manifest/config, loaded/pulled identity, automatic cleanup and fresh gate-off/no-op. The public destination was created through the existing management session; PAT/IAM/secrets and source policy were unchanged. A local 2-CPU/6-GiB/swap=0 cold probe established readiness without adding a measurement-only stage or production guard. Its counters do not represent live E2 memory/disk measurements. The shared 8 GiB runner and cartservice-only memory policy remain unchanged. Retained aggregate: 4/11, complete=false; no full workload/runtime acceptance or release is claimed.

## Safe request Git diagnostics v2

[Diagnostic schema and limits](git-failure-diagnostics.md) define additive byte-count/scan-omission fields for new wrapper-generated failures. Legacy records/messages remain unchanged; raw process text and exception chaining remain suppressed. Run 51351065610 failed at handoff-fetch 128/unclassified before capacity; its root cause and missing observations remain unknown. This offline diagnostic improvement is not a currencyservice acceptance fix. At that implementation stage runtime pins/image were unchanged and aggregate was 4/11, complete=false; current acceptance status follows below.

Earlier currencyservice acceptance and five-component coverage are recorded in [run 51363020753](evidence/issue-3/51363020753-1/README.md). One dispatch passed build/push, identity checks and automatic cleanup, followed by gate=false/Ready200/canonical no-op. At that cycle both pins used d714ce25396829447ce46ca6739741123e763bbd; controller digest stayed unchanged. Original source readiness probe was reused, not measured anew. Historical 4/11 snapshots above describe the earlier cycle; aggregate at that cycle was 5/11, complete=false. Previous handoff-fetch cause remains unknown and deliberate live Git failure-artifact acceptance remains pending. No further dispatch or complete workload/release acceptance is implied.

Recommendationservice [run 51631106128](evidence/issue-3/51631106128-1/README.md) failed during hosted handoff-fetch on c35a729, before capacity. Exit 128/category unclassified; diagnostic v2 records stdoutBytes=0, stderrBytes=49, stderrScanTruncated=false. Raw stderr is not retained, so the exact cause remains unknown. The separate 30-day artifact contains only safe failure.json; normal request upload/capacity/build/measure were skipped. No VM/disk/runner/IP was allocated, registry tag count remains zero, and no result/index/image was published. Fresh gate-off restored gate=false, Ready/200/traffic 100%, both pins c35a729, unchanged f23dcac controller digest and canonical Terraform no-op. No rerun/redispatch or IAM/secrets change. At that failed cycle, aggregate stayed **9/11, complete=false**; recommendationservice and shippingservice were pending. Observed safe v2 artifact and blocked capacity/build are verified; deliberately injected/broader failure acceptance is not claimed. No fix or prior Git cause is established.


Recommendationservice [run 51810297719](evidence/issue-3/51810297719-1/README.md) failed hosted handoff-fetch on f83fcdc, before capacity. One new dispatch, attempt 1; no retry/rerun/redispatch. Diagnostic v3 records exit 128/unclassified, stdoutBytes=0, stderrBytes=49, no truncation and stderrPrefixes=[fatal]. This is a format observation, not a cause or proof of a fix. Safe 30-day failure artifact upload succeeded; normal upload/capacity/build/measure were skipped. No capacity or application image/result/index was produced. Gate=false, Ready/200/traffic 100%, both pins f83fcdc, unchanged f23dcac controller digest and canonical no-op were restored. No capacity/runs/locks or IP usage remains; no manual deletion or IAM/secrets change. At that cycle, the earlier failure and nine-component aggregate bytes were unchanged at **9/11, complete=false**. Recommendationservice and shippingservice were pending; issue #3 remains open and bounded two-build concurrency stays separate mandatory v0.2.0 work.


Recommendationservice [run 51821903445](evidence/issue-3/51821903445-1/README.md) passed exactly one owner-authorized publication acceptance on 6a1eabd: build/push, source/plan/run references, raw manifest/config hashes and loaded/runner-pulled/operator-pulled identity verified. Automatic runner/VM/disk/IP cleanup was confirmed under the runner identity, with no remaining capacity/active runs/locks. Fresh gate-off restored gate=false, Ready/health 200/traffic 100%, both pins 6a1eabd, unchanged f23dcac controller digest and canonical no-op. Existing repository/PAT and exact-source c35a729 local benchmark were reused; no resources/guards/source policy or IAM/secrets changed. No controller rebuild/publication, Smoke, rerun/retry/redispatch or shippingservice dispatch occurred. At that cycle, ten original dispatch bundles aggregated to **10/11, complete=false**, preserving separate source/run/attempt/tooling/workflow/digest references. At that cycle, shippingservice remained pending. Historical failures 51631106128 and 51810297719 remain unchanged; success does not establish or fix their cause, and the v4 failure-artifact branch was not exercised. Issue #3 stays open; bounded two-build concurrency remains separate mandatory v0.2.0 work. Full workload/runtime acceptance and release readiness are not claimed.


Shippingservice [run 51973213629](evidence/issue-3/51973213629-1/README.md) passed exactly one owner-authorized acceptance on debaa93: build/push, raw manifest/config, source/plan/run references and loaded/runner-pulled/operator-pulled identity verified. Automatic runner/VM/disk/IP cleanup was independently observed under runner identity; capacity/active runs/locks and IP usage are zero. Fresh gate-off restored gate=false, Ready/health 200/traffic 100%, both pins debaa93, unchanged f23dcac controller digest and canonical Terraform no-op. Public shippingservice repository was created through the existing management session after manual login; PAT and IAM/secrets were unchanged. A constrained exact-source local cold probe passed; its counters are not live E2 guest measurements. No resources/guards/concurrency/source-policy/controller image changed; no Smoke, measurement-only, retry/rerun/redispatch, release/tag or downstream execution. Eleven original dispatch bundles now form **11/11, complete=true, missingComponents=[]**, preserving separate producing references and original bytes/hashes, with no common build run. This completes image publication only: full workload/runtime acceptance, downstream deployment and v0.2.0 readiness remain pending; bounded two-build concurrency is separate mandatory work. Historical failure evidence is preserved, causes remain unknown and no fix is claimed. [Issue #3 completion assessment](issue-3-completion-assessment.md) is for owner review; the issue remains open.
