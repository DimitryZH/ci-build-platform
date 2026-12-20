# CI Build Platform Roadmap

Last reviewed: 2026-12-18. Current main: `149f9b3a4192cfe2a95ef73faaf603a2a8f14961` (merged PR #7).

## Release direction

The current published release is [v0.1.0](https://github.com/DimitryZH/ci-build-platform/releases/tag/v0.1.0). The next target is **v0.2.0 — Concurrent Microservice Builds**: verified Trail Supply image publication followed by bounded execution of two concurrent microservice builds on independent ephemeral runners.

The target is a capability commitment, not a release announcement. Changes merged into main and infrastructure validation do not by themselves satisfy release acceptance.

| Track | Current status | Completion gate |
|---|---|---|
| Platform foundation and runner lifecycle | Accepted for sample smoke | Two successful fresh-capacity cycles with independently observed automatic cleanup |
| Trail Supply frontend | Implementation merged in PR #7; Linux startup tests passed; controller deployed with execution disabled; live frontend publication pending | Real build, push, digest verification, retained results and cleanup |
| Complete Trail Supply publication | Pending; tracked by issue #3 | All 11 source components, complete publication index and reusable source/build associations |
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

Preparation verified at current main: all five Linux startup tests passed in the
locally built controller with networking disabled. The local linux/amd64 image,
embedded source/profile hashes, non-root execution, runner Terraform validation
and closed-gate behavior passed. The controller image has since been published to Artifact Registry and verified
by manifest digest. The reviewed gate-false deployment plan has been applied; Cloud Run is Ready
with the verified digest and current-main workflow pins. Canonical platform
plan is no-op. No frontend application image has been built or published.
The historical offline status record retains its original skipped-test context;
new operational evidence remains private until the next appropriate evidence PR.

Frontend publication acceptance passed in [run 50408381980](https://github.com/DimitryZH/ci-build-platform/actions/runs/50408381980) on `939580a`, including independent manifest/config verification, immutable pull and automatic cleanup. Its index remains partial, frontend 1/11, complete=false; this does not complete issue #3 or establish a new release.

The later fresh acceptance [run 50676310478](https://github.com/DimitryZH/ci-build-platform/actions/runs/50676310478) failed in hosted source checks before capacity. Only `CalledProcessError` was retained, so the exact Git cause remains unconfirmed. No new image was published; gate=false, Cloud Run Ready, empty capacity and canonical Terraform no-op were verified. Safe Git diagnostics and offline regression address the evidence gap; no successful rerun is claimed.

Earlier attempts [50351893343](https://github.com/DimitryZH/ci-build-platform/actions/runs/50351893343) and [50386972197](https://github.com/DimitryZH/ci-build-platform/actions/runs/50386972197) failed before push on Buildx metadata and Docker store identity checks, respectively. Both cleaned up automatically and returned the gate to false; their corrections were merged in PRs #8 and #9.

Remaining work:

1. Keep execution disabled while resolving publication prerequisites and preparing a separately authorized frontend acceptance step. Controller deployment is complete; it is not live application acceptance.
2. Reconfirm exact merged workflow/source identities and publication credentials at execution time. Scoped Docker Hub pull/push grant was observed and both Actions publisher secrets were updated from the validated owner-supplied PAT. The public frontend repository now exists and is empty. These prerequisites are ready; live publication still requires a separate bounded acceptance authorization.
3. Run one explicitly authorized frontend dispatch on fresh capacity. Verify push, manifest retrieval by digest, config/image identity, platform and OCI source revision.
4. Retain actual request/build identities, plans, result files and failure evidence. The frontend index remains explicitly partial: **1 of 11**.
5. Independently observe automatic VM, disk, address and runner cleanup and absence of live locks. Then validate another fresh dispatch under a separate bounded acceptance step.

Acceptance requires executed evidence. Offline registry fakes and a merged workflow are not live publication acceptance. Do not retry an ambiguous provisioning/publication failure automatically.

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
- The frontend slice uses candidate ID `trail-supply-1.0.0-candidate-<buildRunID>` with `complete=false`. Multi-dispatch complete-set identity and composition must be explicitly defined; do not silently reuse partial semantics.
- Downstream image selection uses `repository@sha256:...`. Keep manifest digest, config digest and local image ID distinct.
- Review/version incompatible producer-consumer metadata changes. CI remains independent of Helm environment values.
- Source/plan verification does not guarantee byte-identical image rebuilds when external build inputs remain mutable.

## Deferred scope and maintenance

Do not expand current work into Kubernetes runners, arbitrary untrusted builds, organizations/additional repositories, automatic change detection, event-driven cross-repository dispatch, cryptographic provenance, or broad infrastructure generalization. Redis mirroring requires separate reviewed work and independent source/destination equality evidence.

Update this roadmap with implementation changes and actual acceptance evidence. Use existing issue #3 for track A; create only the scoped concurrency work needed after its design is reviewed. Avoid issues/PRs per microservice when a cohesive change suffices. Future release numbers beyond v0.2.0 are not assigned here.

For the current step, review the build-output metadata correction and prepare a separately authorized frontend acceptance with the execution gate closed. Do not begin concurrency implementation before the single-service publication path has live acceptance.
