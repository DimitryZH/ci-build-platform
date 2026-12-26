# CI Build Platform Roadmap

Verified remote main and both runtime approvals: `debaa9308f78bb46060dd2597135397f6f0c402a` (owner-merged PR #32). Controller digest remains `sha256:f23dcacdcc114d6e549d25f5d7eee194ce9f9c54cae3a596943624865e21efdf`; gate=false, Ready/health 200/traffic 100% and canonical Terraform no-op. Shared singleton remains e2-standard-2 (2 vCPU/8 GiB). Shippingservice run 51973213629 passed publication/identity/automatic cleanup. Eleven original dispatch bundles cover **11/11, complete=true, missingComponents=[]**. Image publication is complete; issue #3 remains open for owner completion review. Full workload/runtime acceptance, downstream deployment and v0.2.0 readiness are not claimed; bounded two-build concurrency remains separate required work.

## Release direction

The current published release is [v0.1.0](https://github.com/DimitryZH/ci-build-platform/releases/tag/v0.1.0). The next target is **v0.2.0 — Concurrent Microservice Builds**: verified Trail Supply image publication followed by bounded execution of two concurrent microservice builds on independent ephemeral runners.

The target is a capability commitment, not a release announcement. Changes merged into main and infrastructure validation do not by themselves satisfy release acceptance.

| Track | Current status | Completion gate |
|---|---|---|
| Platform foundation and runner lifecycle | Accepted for sample smoke | Two successful fresh-capacity cycles with independently observed automatic cleanup |
| Trail Supply frontend | Two successful cycles with distinct fresh capacity, verified publication and automatic cleanup; partial 1/11; gate=false | Completed for the frontend slice; extend through reviewed all-eleven publication |
| Complete Trail Supply publication | All eleven components live-verified; retained aggregate 11/11, complete=true, missingComponents=[]; issue #3 completion awaits owner review | All 11 source components, complete publication index and reusable source/build associations |
| Two-build concurrency | Planned; design and implementation pending | Two overlapping builds, a third accepted request waiting at capacity, execution isolation and cleanup |
| v0.2.0 publication | Pending | Both complete Trail Supply publication and concurrent-execution acceptance |

This roadmap owns CI platform capabilities, capacity, lifecycle and release acceptance. The shared **Trail Supply Integration Roadmap** owns cross-project dependencies and end-to-end acceptance. Keep the two plans aligned without duplicating downstream implementation ownership.

## Architecture and responsibility boundaries

The implemented control path is GitHub Actions → Cloud Run controller → runner Terraform → GCE. The foundation uses separate bootstrap, platform and runner roots/states. The controller manages runner capacity, not its own Cloud Run deployment or platform IAM.

| Area | Responsibility |
|---|---|
| Application Modernization Lab | Trail Supply source, Dockerfiles, build contract/planner and application runtime contract |
| CI Build Platform | Reviewed source selection, build execution, publication, verified image identities and producing-run metadata |
| Artifact Registry | Controller image delivery to Cloud Run by verified digest |
| Docker Hub | Published Trail Supply application/helper images |
| Container Platform | CI-result intake, full release composition, external-dependency policy, registry/runtime validation and release review |
| SRE Platform | Helm, environment configuration, GitOps deployment, telemetry infrastructure and operational acceptance |

Container Platform composes and approves releases. A CI publication index, including a complete one, is neither an approved deployable release nor cryptographic provenance. Secure Delivery Platform intake is outside this roadmap's current release gate.

## Accepted foundation

The following implementation supports the next release; it does not establish application publication or concurrency acceptance:

- A single public repository with owner-only execution controls, independently checked repository/run identity, reviewed workflow pins and replay protection.
- Explicit execution approval, disabled by default; secret payloads remain outside Terraform and public artifacts.
- A non-root controller image delivered through Artifact Registry by digest.
- Dedicated runner networking and scoped identities; runtime backend access and platform-state read denial tested under the controller identity.
- Fresh ephemeral runner capacity, bounded provisioning, Terraform/GCS locking and failure reconciliation.
- A STANDARD E2 runner with `MIGRATE`, `automatic_restart=false`, a 5,400-second `DELETE` runtime limit and an auto-delete boot disk.
- Two successful sample smoke cycles with distinct VM, disk and runner identities, automatic cleanup and no manual resource deletion.

Lifecycle evidence: [first sample cycle](https://github.com/DimitryZH/ci-build-platform/actions/runs/50141316267), [second sample cycle](https://github.com/DimitryZH/ci-build-platform/actions/runs/50143716918).

Sample success does not establish that a larger application build fits the same machine, disk or timeout budget. Validate those limits against measured Trail Supply builds. Configuring the 90-minute deadline is distinct from testing its expiry path.

## A. Complete Trail Supply integration

Implementation task: [issue #3 — Enable Trail Supply builds and complete live publication acceptance](https://github.com/DimitryZH/ci-build-platform/issues/3).

### A1. Frontend publication

The first slice is implemented in [PR #7](https://github.com/DimitryZH/ci-build-platform/pull/7). It binds a reviewed frontend profile to source, contract, full/selection plans, workflow approval and publication destination. Its separate controller workflow pin is empty by default.

Selected application baseline:

- Source version: `1.0.0`; tag: `trail-supply/v1.0.0`.
- Source commit: `e6a3be1aedebbca3573e7811bda8ceeb7f986c29`.
- Handoff-record commit: `b9f7f5ca943de284cc751441586aa8fb3a47fc99`.
- Workload: `workloads/trail-supply/`; platform: `linux/amd64`.
- First destination: `docker.io/dmitryzhuravlev/trail-supply-frontend`.

The checked-in reviewed profile and AML contract/planner are authoritative. Do not copy these coordination values into a second executable inventory.

Platform preparation and deployment were verified before the accepted frontend run:
all five Linux startup tests passed in the local controller with networking disabled.
The controller image was published to Artifact Registry and deployed by verified
digest. At the latest operational check, Cloud Run was Ready with gate=false,
both workflow pins at the reviewed main baseline, no capacity or active locks,
and canonical Terraform no-op. Sanitized publication and failure evidence are
retained in the [frontend evidence bundle](docs/evidence/issue-3/README.md); raw operational logs remain private.

Frontend publication acceptance passed in [run 50408381980](https://github.com/DimitryZH/ci-build-platform/actions/runs/50408381980) on `939580a`, including independent manifest/config verification, immutable pull and automatic cleanup. Its index remains partial, frontend 1/11, complete=false; this does not complete issue #3 or establish a new release.

Between the successful cycles, fresh acceptance [run 50676310478](https://github.com/DimitryZH/ci-build-platform/actions/runs/50676310478) failed in hosted source checks before capacity. Only `CalledProcessError` was retained, so the exact Git cause remains unconfirmed. No new image was published; gate=false, Cloud Run Ready, empty capacity and canonical Terraform no-op were verified. Safe Git diagnostics and offline regression were merged in PR #10. Its exact historical cause remains unknown; no rerun of this failed attempt was performed.

A new dispatch [run 50694286565](https://github.com/DimitryZH/ci-build-platform/actions/runs/50694286565) on `5e4d56f` passed source preparation, build/push, independent raw manifest/config and immutable-pull checks, and automatic cleanup. Its VM, disk and runner IDs differ from run 50408381980, completing the subsequent fresh-capacity criterion for the frontend slice. Both runs returned gate=false, Cloud Run Ready and canonical Terraform no-op. Both publication indexes remain partial, frontend 1/11, complete=false. The successful request did not execute the Git-failure diagnostic branch and does not prove the cause of 50676310478.

Earlier attempts [50351893343](https://github.com/DimitryZH/ci-build-platform/actions/runs/50351893343) and [50386972197](https://github.com/DimitryZH/ci-build-platform/actions/runs/50386972197) failed before push on Buildx metadata and Docker store identity checks, respectively. Both cleaned up automatically and returned the gate to false; their corrections were merged in PRs #8 and #9.

Remaining work:

1. Keep gate=false outside separately authorized executions. Preserve both successful frontend cycles and the intervening failed cycle as distinct evidence.
2. Preserve the merged/deployed [all-component implementation and runbook](docs/trail-supply-publication.md), complete index and original inputs for [issue #3 owner completion review](docs/issue-3-completion-assessment.md). Any future rebuild requires separate authorization and fresh prerequisites.
3. Preserve the complete **11/11, complete=true, missingComponents=[]** aggregate from eleven original dispatch bundles with independent producing references. Future partial submissions must remain partial; two frontend cycles still cover one component.
4. Keep the historical Git cause unconfirmed. Deliberate live acceptance of the diagnostic failure branch remains pending; do not inject failures or dispatch automatically.
5. All-eleven image publication is complete; finish the separate bounded two-build concurrency track before claiming CI v0.2.0 readiness. No complete workload/runtime acceptance or release is claimed.

Acceptance requires executed evidence. Offline registry fakes and a merged workflow are not live publication acceptance. Do not retry an ambiguous provisioning/publication failure automatically.

### Accepted component slices and partial aggregation

[Run 50847413260](https://github.com/DimitryZH/ci-build-platform/actions/runs/50847413260) on `ce81cd9` passed one components-profile dispatch, request v3, adservice build/push, retained v2 dispatch-index checks, raw registry manifest/config verification and independent immutable pull. It exercised the PR #13 Docker inspect default-field correction with unchanged identity/hash checks. Runner/VM/disk deletion, IP release and absent locks were verified; a fresh gate-off plan restored gate=false, Ready/health 200 and canonical Terraform no-op. See the [sanitized cycle summary](docs/evidence/issue-3/50847413260-1/status.json).

[Cartservice run 51155762016](https://github.com/DimitryZH/ci-build-platform/actions/runs/51155762016) on `843ebab` passed one ordinary acceptance dispatch/attempt 1 on the shared e2-standard-2 runner. Memory v2 measured MemAvailable 7070.45 MiB above 3328 MiB, verified BuildKit 3072 MiB/swap=0, no OOM, and builder removal; peak at cap and one pressure max event are retained. Build/push, raw registry manifest/config and loaded/runner-pulled/operator-pulled identity passed. Automatic runner/VM/disk/IP cleanup and fresh gate-off/Ready/health 200/canonical no-op were verified. See the [sanitized cycle](docs/evidence/issue-3/51155762016-1/README.md).

[Checkoutservice run 51185433841](https://github.com/DimitryZH/ci-build-platform/actions/runs/51185433841) on `c2e6a77` passed exactly one acceptance dispatch/attempt 1, unchanged components profile/source policy and shared 8 GiB runner. The public Docker Hub destination was created using the existing management session; PAT/Actions secrets were unchanged. One local cold Go build probe at 2 CPU/6 GiB/swap=0 passed in 106.19 s with 1.74 GiB peak, 1.82 GiB conservative storage and no OOM. Those are local readiness metrics, not live E2 guest counters. The ordinary live build/push, raw manifest/config, loaded/runner-pulled/operator-pulled identity and exact artifacts passed. Automatic runner/VM/disk/IP cleanup, fresh actual-state gate-off, Ready/health 200 and canonical Terraform no-op passed. No measurement-only mode, new runtime guard, resize, retry or redispatch was used. See [sanitized evidence](docs/evidence/issue-3/51185433841-1/README.md).

The [partial publication set](docs/evidence/issue-3/partial-frontend-adservice/README.md) imports eleven original standalone dispatch bundles, preserving source/run/attempt/tooling/workflow/digest and retained plan associations. No common build run is assigned. Current status is **11/11, complete=true, missingComponents=[]**; no publication component is missing. Stable aggregate path is preserved; content-addressed set identity changes with membership. Previous 10/11 and earlier sets remain traceable in metadata/Git history. These are published images, not complete workload/runtime acceptance or an approved release.

### A2. All eleven components and producer completeness

Extend the accepted frontend path through reviewed explicit selections and destination allowlists. Build all eleven components defined by the selected AML contract, including its auxiliary loadgenerator. Redis remains an external dependency, not a twelfth AML build.

- Use measured CPU, memory, disk and timeout requirements. Sequential dispatches or bounded batches are valid for this track.
- Preserve source checkout/input-byte checks, contract verification, full-plan and selection-plan identities, artifact/run correlation and retry controls.
- Emit versioned per-component results and a complete machine-readable publication index resolving to actual retained plans/results and verified manifest digests.
- Preserve the producing run, attempt and tooling/workflow identity for every component, including aggregation across separate dispatches. Do not invent one common producing run for a multi-run set.
- Reject missing, duplicate, incompatible or mismatched results. A partial set remains partial and cannot satisfy full publication acceptance.
- Make later explicitly selected source/component updates use the same supported workflow/helpers without manual digest transcription or repeated edits to integration logic. Define affected rebuild sets for shared inputs; automatic change detection is later scope.
- Preserve historical image families and evidence. Record the disposition of [legacy issue #1](https://github.com/DimitryZH/ci-build-platform/issues/1) explicitly without claiming its original live scenario passed.

Acceptance: all eleven actual images resolve by verified digest from the selected source, the complete index preserves truthful source/build associations, subsequent clean capacity works, and cleanup is evidenced. Close issue #3 manually only after its acceptance criteria are satisfied.

## B. Establish two concurrent microservice builds

This is a separate capability track after A, not an implicit expansion of issue #3. Design may proceed alongside A, but implementation must preserve the accepted producer interface and source/build/image identities.

### B1. Capacity and lifecycle design

The current singleton runner, shared workflow concurrency group, overlap rejection and single runner Terraform state are intentional current limits. Removing a concurrency guard or changing a matrix size does not establish safe concurrent capacity.

Before implementation, review a design covering:

- A global limit initially set to **two active runners**, unique allocation/VM/runner identities and idempotent request ownership.
- Bounded queue/admission semantics: at the limit of two, a third accepted request waits and later runs. Define queue capacity, expiry, rejection, cancellation and observable status.
- Safe separation of concurrent lifecycle operations and state/locks. Select the provisioning mechanism through design review; retain Terraform-managed foundation without mandating a new scheduler, Kubernetes or a particular per-run state design in this roadmap.
- Fair allocation between independent dispatches and component jobs from one workload, with no accidental capacity monopoly.
- Timeout, startup failure, controller interruption, cancellation, orphan discovery and cleanup reconciliation that affect only the owning allocation.
- Cost bounds, resource inventory and trust checks under overlapping requests. Every workload still requires owner-reviewed source and execution authorization.

### B2. Execution and output isolation

Implement admission, allocation and build routing together with allocation-scoped cleanup. Keep credentials and results isolated between jobs. A failed or cancelled request must not terminate another request's runner, consume its artifact, or publish under its image identity.

Demonstrate both:

1. Two independent owner requests building microservices with measured execution overlap on different ephemeral runners.
2. One reviewed multi-component selection using the same bounded capacity and producing correctly correlated per-component outputs. Keep complete-set aggregation distinct from merely creating multiple VMs.

### B3. Concurrency acceptance

- Two real build intervals overlap; retain run/job timestamps and distinct runner/VM identities.
- With the active-runner limit fixed at two, a third accepted request waits, receives capacity after a slot is released and completes without manual redispatch.
- Cancellation/failure of one allocation leaves the other executing correctly; timeout/orphan recovery is evidenced.
- Every published result retains the right source, component, request, attempt, tooling and image digest. Aggregation never combines incompatible identities.
- All allocations are reclaimed; no live runner, VM, disk, address or stale blocking lease remains after acceptance.
- Measure queue delay, provisioning time, build duration, active capacity and estimated resource use. Compare a controlled workload with the singleton baseline; do not promise linear speedup.

## v0.2.0 release gate

- [ ] Track A: frontend and all eleven Trail Supply components pass live publication acceptance.
- [ ] Complete publication index and per-component results have stable, documented semantics usable by Container Platform.
- [ ] Track B: independent and component-level parallel builds use globally bounded capacity.
- [ ] A third accepted request queues and subsequently runs at the two-runner limit.
- [ ] Cancellation, failure, timeout/orphan handling and independent cleanup are evidenced.
- [ ] Relevant offline tests, Linux startup checks, workflow lint, Terraform checks and bounded live scenarios pass; skipped checks and limitations are explicit.
- [ ] Public documentation/evidence describes final capabilities, release differences, operating limits and compatibility.
- [ ] Release review is complete and historical issue disposition is explicit.

Successful sequential publication may unblock Container Platform and SRE work before concurrency is complete. Publishing CI v0.2.0 does not require downstream deployment completion; downstream end-to-end acceptance remains a separate shared-roadmap gate.

## Identity and compatibility rules

- Keep CI platform version `v0.2.0`, application source version `1.0.0`, build execution identity, publication-set identity and metadata schema versions separate.
- New application/helper images use reviewed `trail-supply-*` destinations. Preserve historical `online-shop-*` images.
- The accepted first-slice build tag is `sha-<sourceSHA>-q<requestRunID>a<requestAttempt>-b<buildRunID>a<buildAttempt>`. Reject occupied tags; do not describe a pre-push check as registry-enforced immutability against other writers.
- The existing frontend slice retains v1 candidate ID `trail-supply-1.0.0-candidate-<buildRunID>` with `complete=false`. New dispatch/set indexes use v2 and content-addressed publicationSetId; each component retains its own producing reference. Duplicate components are rejected and complete=true requires all eleven verified results. See the [index contract](docs/trail-supply-publication.md#metadata-compatibility-and-identity).
- Downstream image selection uses `repository@sha256:...`. Keep manifest digest, config digest and local image ID distinct.
- Review/version incompatible producer-consumer metadata changes. CI remains independent of Helm environment values.
- Source/plan verification does not guarantee byte-identical image rebuilds when external build inputs remain mutable.

## Deferred scope and maintenance

Do not expand current work into Kubernetes runners, arbitrary untrusted builds, organizations/additional repositories, automatic change detection, event-driven cross-repository dispatch, cryptographic provenance, or broad infrastructure generalization. Redis mirroring requires separate reviewed work and independent source/destination equality evidence.

Update this roadmap with implementation changes and actual acceptance evidence. Use existing issue #3 for track A; create only the scoped concurrency work needed after its design is reviewed. Avoid issues/PRs per microservice when a cohesive change suffices. Future release numbers beyond v0.2.0 are not assigned here.

Frontend, adservice, cartservice, checkoutservice, currencyservice, emailservice, loadgenerator, paymentservice, productcatalogservice, recommendationservice and shippingservice publication slices are live-verified. Eleven original dispatch bundles form 11/11, complete=true, missingComponents=[]. Keep gate=false; issue #3 remains open for owner completion review. Complete workload/runtime acceptance and release readiness remain pending; concurrency stays separate.

Cartservice's [3072/768/256 MiB memory budget](docs/trail-supply-publication.md#cartservice-memory-budget), bounded BuildKit, host-memory preflight and pressure/OOM diagnostics are merged in PR #15. Both workflow approval pins were updated to `0d0fccf` with gate=false and the controller digest preserved. Its public destination is ready. The separately authorized single acceptance [run 50904854786](https://github.com/DimitryZH/ci-build-platform/actions/runs/50904854786) failed during hosted handoff-fetch (exit 128, unclassified), before capacity. No memory-budget/build/push acceptance or cartservice publication occurred; gate=false, Ready, empty capacity and canonical no-op were restored. The exact cause remains unknown. Expanded safe Git classification is an offline-tested diagnostic improvement, not proof of a fix; future live acceptance requires separate authorization and fresh pins/plans for the reviewed main. At that point coverage remained partial 2/11; bounded two-build concurrency remains the separate required v0.2.0 track.

PR #16 was subsequently merged and both workflow pins updated to `2c23e80` with gate=false and the same controller digest. New [run 50947343291](https://github.com/DimitryZH/ci-build-platform/actions/runs/50947343291) passed source preparation but failed memory preflight before the dedicated builder/build/push. Its v1 artifact lost MemTotal/MemAvailable because the check raised before assigning the snapshot; configured limits are not measurements. Exact available memory and numeric shortfall remain unknown. Automatic runner/VM/disk/IP cleanup and final gate=false/Ready/canonical no-op were confirmed; no cartservice image was published. The [v2 memory evidence and measurement-only path](docs/trail-supply-publication.md#failed-preflight-measurements-and-compatibility) preserve actual/nullable values and fixed assessment reasons before admission failure, without lowering 3328 MiB or changing the 3072 MiB/swap=0 cap. PR #17 merged as c68173b preserves safe measurements before admission failure. PR #18 then supplied the explicit measurement-only path; its executed result and the subsequent owner decision are recorded below. At that point live measurements remained pending; the later measurement does not establish normal acceptance headroom or cartservice publication acceptance. This is an offline-tested evidence correction, not an acceptance fix; coverage at that point stayed partial 2/11, complete=false, with concurrency still the separate required v0.2.0 track.


The existing Trail Supply workflow implements acceptance/measurement-only modes with dispatch-bound request v4 for measurement and unchanged v2/v3 publication requests. [Measurement run 51111029011](https://github.com/DimitryZH/ci-build-platform/actions/runs/51111029011) on ad00247 collected valid accounting: MemTotal 4103131136 bytes (~3913.05 MiB), MemAvailable 3198181376 bytes (~3050.02 MiB), below the unchanged 3328 MiB threshold. Collection passed, admission remained failed/insufficient-memory, build was skipped, cleanup completed and gate=false/Ready/canonical no-op were restored. This phase omitted normal docker-container/registry overhead; it does not reconstruct older measurements or prove normal acceptance headroom. Coverage at that point remained partial 2/11, complete=false.

The owner approved the additional temporary cost and chose **e2-standard-2 (2 vCPU/8 GiB) for the common singleton runner**, not further optimization for 4 GiB. PR #19 merged as `843ebab`; one exact-main controller image was built, published and deployed under separate authorization with gate=false and both pins at that revision. Verified digest: `sha256:f23dcacdcc114d6e549d25f5d7eee194ce9f9c54cae3a596943624865e21efdf`. Disk/network/identity/lifecycle/deadlines, singleton guards/cleanup and cartservice cap 3072 MiB/swap=0/MemAvailable >=3328 MiB remained unchanged. The [rollout checklist](docs/shared-runner-8g-deployment.md) records why runner Terraform required an image rebuild; that deployment is complete.

The next authorized live step was executed as one full cartservice acceptance, run `51155762016`: ordinary memory guard, build/push, image identity verification, automatic cleanup, fresh gate-off and canonical no-op all passed. There was no repeated measurement-only cycle, retry or redispatch. PR #20 retained that original result in the aggregate at **3/11, complete=false**. Both workflow approvals were subsequently updated to c2e6a77 with gate=false, unchanged image digest and canonical no-op. Do not repeat cartservice merely to update evidence. Full workload/runtime acceptance and release readiness remain pending. Issue #3 still owns frontend followed by all eleven publications; two-build concurrency remains the separate required v0.2.0 track. The subsequent checkoutservice cycle and current coverage are recorded below.

The separately owner-authorized checkoutservice cycle `51185433841` completed the next slice. At that cycle, original dispatch bundles aggregated to **4/11, complete=false**, with seven source components pending. Keep gate=false outside separately authorized single-component cycles. This pass created only the public checkoutservice destination, performed one application acceptance and normal gate/provision/cleanup cycle, then retained sanitized evidence; no controller rebuild/publication, IAM/secrets change, retry or redispatch occurred. No further dispatch is implied by this evidence PR. Issue #3 remains open for all eleven publications; two-build concurrency stays the separate required v0.2.0 track.

Currencyservice acceptance [run 51351065610](https://github.com/DimitryZH/ci-build-platform/actions/runs/51351065610) on `9761820` failed during hosted handoff-fetch, exit 128/category unclassified, before capacity. Build/measure were skipped; no currencyservice image/result/index was produced. A fresh gate-off restored gate=false, Ready/health 200 and canonical no-op; no capacity/runs/locks remained. At that failed cycle, both runtime approvals used `9761820c7d4248e600fb03da503ff14fffc9b068`; controller digest f23dcac remains unchanged. Exact cause is unknown. [Git diagnostics v2](docs/git-failure-diagnostics.md) adds safe nullable byte-count/scan-omission metadata to future failures with offline regression; it does not recover old output or establish a fix. Implementation does not update runtime pins or authorize a new live cycle. Coverage at that failure stayed partial **4/11, complete=false**; issue #3 remains open, and concurrency stays the separate required v0.2.0 track.

Currencyservice [run 51363020753](docs/evidence/issue-3/51363020753-1/README.md) subsequently passed exactly one owner-authorized acceptance on d714ce2: build/push, raw manifest/config, source and loaded/pulled identity, artifact hashes and automatic runner/VM/disk/IP cleanup. Pins-only and gate-only plans were checked/applied; fresh gate-off restored false, Ready/200 and canonical no-op, with unchanged controller digest and IAM/secrets. Existing public repository/PAT and prior exact-source local readiness probe were reused. At that cycle aggregate reached **5/11, complete=false** with original per-component bytes/references. This success does not establish the previous Git failure cause or prove its fix; deliberate live failure-artifact acceptance remains pending. No further dispatch was implied. At that point six components remained pending, issue #3 stays open and bounded two-build concurrency remains separate mandatory v0.2.0 work.

Emailservice [run 51436501366](docs/evidence/issue-3/51436501366-1/README.md) passed exactly one owner-authorized acceptance on d6340e1: build/push, source/raw manifest/config and loaded/pulled identity, artifact hashes, automatic runner/VM/disk/IP cleanup, fresh gate-off and canonical no-op. At that cycle both pins used d6340e1; controller digest and IAM/secrets remain unchanged. Existing PAT was used; public emailservice repository was created through the management session. A local cold probe checked readiness without adding modes/guards or changing resources. At that cycle original dispatch bundles aggregated to **6/11, complete=false**, retaining individual producing references. At that point five components remained pending; issue #3 stays open. Complete workload/runtime acceptance and release readiness are not claimed; bounded two-build concurrency remains separate mandatory v0.2.0 work.
Loadgenerator [run 51499862106](docs/evidence/issue-3/51499862106-1/README.md) passed exactly one owner-authorized publication acceptance on 95eff7b. Build/push, raw manifest/config, source/loaded/pulled identity, artifacts and automatic cleanup passed. Gate=false, Ready/health 200/traffic 100%, both pins 95eff7b, unchanged f23dcac controller digest and canonical Terraform no-op. Automatic runner/VM/disk/IP cleanup was verified; capacity/active runs/locks are absent. PAT and IAM/secrets are unchanged; no controller rebuild/publication or retry/redispatch. At that cycle, original dispatch bundles aggregated to **7/11, complete=false**. At that cycle, four components, complete workload/runtime acceptance and release readiness were pending. Issue #3 remains open for all eleven publications; Redis stays external and bounded two-build concurrency remains separate mandatory v0.2.0 work. This is image publication acceptance, not execution of Locust or acceptance of workload load/performance. Earlier Git failure causes remain unknown; deliberate live failure-artifact acceptance is pending.
Paymentservice [run 51611451442](docs/evidence/issue-3/51611451442-1/README.md) passed exactly one owner-authorized publication acceptance on ae4ade9. Build/push, raw manifest/config, source/loaded/pulled identity, artifacts and automatic cleanup passed. Gate=false, Ready/health 200/traffic 100%, at that cycle both pins ae4ade9, unchanged f23dcac controller digest and canonical Terraform no-op. Automatic runner/VM/disk/IP cleanup was verified; capacity/active runs/locks are absent. PAT and IAM/secrets are unchanged; no controller rebuild/publication or retry/redispatch. At that cycle original dispatch bundles aggregated to **8/11, complete=false**. At that point three components, complete workload/runtime acceptance and release readiness remain pending. Issue #3 remains open for all eleven publications; Redis stays external and bounded two-build concurrency remains separate mandatory v0.2.0 work. This is image publication acceptance; full workload/runtime or performance acceptance is not claimed. Earlier Git failure causes remain unknown; deliberate live failure-artifact acceptance is pending.
Productcatalogservice [run 51627639775](docs/evidence/issue-3/51627639775-1/README.md) passed exactly one owner-authorized publication acceptance on 7f27115. Build/push, raw manifest/config, source/loaded/pulled identity, artifacts and automatic cleanup passed. Gate=false, Ready/health 200/traffic 100%, at that cycle both pins 7f27115, unchanged f23dcac controller digest and canonical Terraform no-op. Automatic runner/VM/disk/IP cleanup was verified; capacity/active runs/locks are absent. PAT and IAM/secrets are unchanged; no controller rebuild/publication or retry/redispatch. At that cycle, original dispatch bundles aggregated to **9/11, complete=false**. At that cycle, two components, complete workload/runtime acceptance and release readiness were pending. Issue #3 remains open for all eleven publications; Redis stays external and bounded two-build concurrency remains separate mandatory v0.2.0 work. This is image publication acceptance; full workload/runtime or performance acceptance is not claimed. Earlier Git failure causes remain unknown; deliberate live failure-artifact acceptance is pending.
Recommendationservice [run 51631106128](docs/evidence/issue-3/51631106128-1/README.md) failed during hosted handoff-fetch on c35a729, before capacity. Exit 128/category unclassified; diagnostic v2 records stdoutBytes=0, stderrBytes=49, stderrScanTruncated=false. Raw stderr is not retained, so the exact cause remains unknown. The separate 30-day artifact contains only safe failure.json; normal request upload/capacity/build/measure were skipped. No VM/disk/runner/IP was allocated, registry tag count remains zero, and no result/index/image was published. Fresh gate-off restored gate=false, Ready/200/traffic 100%, both pins c35a729, unchanged f23dcac controller digest and canonical Terraform no-op. No rerun/redispatch or IAM/secrets change. At that failed cycle, aggregate stayed **9/11, complete=false**; recommendationservice and shippingservice were pending. Observed safe v2 artifact and blocked capacity/build are verified; deliberately injected/broader failure acceptance is not claimed. No fix or prior Git cause is established.

Git diagnostics v3 adds only allowlisted stderr line-prefix observations to
future failures, with bounded scanning and offline regression. Legacy v1/v2
records, category precedence and failure barriers remain unchanged. The cause
of recommendationservice run 51631106128 remains unknown; no fix or acceptance
is claimed. At the v3 implementation stage, following run 51631106128, publication coverage was partial **9/11, complete=false**.
Runtime approvals and gate are unchanged by this implementation; gate stays
false. Issue #3 still covers all eleven publications; bounded two-build
concurrency remains separate required v0.2.0 work. At implementation, live v3 validation was pending; the subsequent observed failure path is recorded below.

Recommendationservice [run 51810297719](docs/evidence/issue-3/51810297719-1/README.md) failed hosted handoff-fetch on f83fcdc, before capacity. One new dispatch, attempt 1; no retry/rerun/redispatch. Diagnostic v3 records exit 128/unclassified, stdoutBytes=0, stderrBytes=49, no truncation and stderrPrefixes=[fatal]. This is a format observation, not a cause or proof of a fix. Safe 30-day failure artifact upload succeeded; normal upload/capacity/build/measure were skipped. No capacity or application image/result/index was produced. Gate=false, Ready/200/traffic 100%, both pins f83fcdc, unchanged f23dcac controller digest and canonical no-op were restored. No capacity/runs/locks or IP usage remains; no manual deletion or IAM/secrets change. At that cycle, the earlier failure and nine-component aggregate bytes were unchanged at **9/11, complete=false**. Recommendationservice and shippingservice were pending; issue #3 remains open and bounded two-build concurrency stays separate mandatory v0.2.0 work.

Git diagnostics v4 adds only closed allowlisted `stderrMessageIds` for future
Git failures, with bounded original-line matching and offline regression.
Categories, exception suppression, v1/v2/v3 compatibility and source/failure
barriers are preserved. Recommendationservice run 51810297719 on f83fcdc failed
handoff-fetch before capacity; v3 observed only fatal, 49 stderr bytes, no
truncation and an unclassified category. Its raw message and historical cause
remain unknown; none of the v4 templates or a fix is established. At implementation, the last
verified runtime approvals were f83fcdc with gate=false/no-op and unchanged
f23dcac controller digest; this implementation changes no runtime pins or gate.
At implementation, retained coverage was partial **9/11, complete=false**. The later
recommendationservice success is recorded below; v4 failure-path validation remains pending. Issue #3
continues to cover all eleven publications; bounded two-build concurrency stays
the separate required v0.2.0 track. No workload acceptance or release is claimed.

Recommendationservice [run 51821903445](docs/evidence/issue-3/51821903445-1/README.md) passed exactly one owner-authorized publication acceptance on 6a1eabd: build/push, source/plan/run references, raw manifest/config hashes and loaded/runner-pulled/operator-pulled identity verified. Automatic runner/VM/disk/IP cleanup was confirmed under the runner identity, with no remaining capacity/active runs/locks. Fresh gate-off restored gate=false, Ready/health 200/traffic 100%, both pins 6a1eabd, unchanged f23dcac controller digest and canonical no-op. Existing repository/PAT and exact-source c35a729 local benchmark were reused; no resources/guards/source policy or IAM/secrets changed. No controller rebuild/publication, Smoke, rerun/retry/redispatch or shippingservice dispatch occurred. At that cycle, ten original dispatch bundles aggregated to **10/11, complete=false**, preserving separate source/run/attempt/tooling/workflow/digest references. At that cycle, shippingservice remained pending. Historical failures 51631106128 and 51810297719 remain unchanged; success does not establish or fix their cause, and the v4 failure-artifact branch was not exercised. Issue #3 stays open; bounded two-build concurrency remains separate mandatory v0.2.0 work. Full workload/runtime acceptance and release readiness are not claimed.

Shippingservice [run 51973213629](docs/evidence/issue-3/51973213629-1/README.md) passed exactly one owner-authorized acceptance on debaa93: build/push, raw manifest/config, source/plan/run references and loaded/runner-pulled/operator-pulled identity verified. Automatic runner/VM/disk/IP cleanup was independently observed under runner identity; capacity/active runs/locks and IP usage are zero. Fresh gate-off restored gate=false, Ready/health 200/traffic 100%, both pins debaa93, unchanged f23dcac controller digest and canonical Terraform no-op. Public shippingservice repository was created through the existing management session after manual login; PAT and IAM/secrets were unchanged. A constrained exact-source local cold probe passed; its counters are not live E2 guest measurements. No resources/guards/concurrency/source-policy/controller image changed; no Smoke, measurement-only, retry/rerun/redispatch, release/tag or downstream execution. Eleven original dispatch bundles now form **11/11, complete=true, missingComponents=[]**, preserving separate producing references and original bytes/hashes, with no common build run. This completes image publication only: full workload/runtime acceptance, downstream deployment and v0.2.0 readiness remain pending; bounded two-build concurrency is separate mandatory work. Historical failure evidence is preserved, causes remain unknown and no fix is claimed. [Issue #3 completion assessment](docs/issue-3-completion-assessment.md) is for owner review; the issue remains open.
