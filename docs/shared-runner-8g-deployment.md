# Shared singleton runner: 8 GiB rollout

Owner-approved configuration: **e2-standard-2, 2 vCPU / 8 GiB RAM**, for the
**common singleton runner**, including Smoke, frontend, adservice and all Trail
Supply components. See [Google's machine specification](https://docs.cloud.google.com/compute/docs/general-purpose-machines#e2_machine_types).
This is not a cartservice-specific pool or another concurrency slot. The extra
ephemeral-runner cost is already approved; do not add another cost approval gate.

Only the runner machine-type literal changes. Preserve 30 GB pd-standard/auto-delete,
the existing subnet and one ephemeral IPv4, service account/scopes, Shielded VM,
STANDARD/MIGRATE/automatic-restart=false, absolute DELETE at 5400s, guest run.sh
70m, workflow 60m, controller deadlines, singleton leases/concurrency and replay
guards. Cartservice still requires MemAvailable >=3328 MiB, a dedicated BuildKit
cap of 3072 MiB and swap=0. Its 768/256 MiB planning allowances stay unchanged;
nominal extra RAM is headroom, not permission to raise the cap or skip the guard.

The size change is deployed from exact main `843ebab9ff20aad2ca8a85bbc73adda6b2d492f3`.
Verified controller digest: `sha256:f23dcacdcc114d6e549d25f5d7eee194ce9f9c54cae3a596943624865e21efdf`.
The image source remains that revision. The last verified value of both runtime pins is
`debaa9308f78bb46060dd2597135397f6f0c402a`, with gate=false, from
[shippingservice run 51973213629](evidence/issue-3/51973213629-1/README.md). [Cartservice run 51155762016](evidence/issue-3/51155762016-1/README.md)
completed ordinary memory guard/build/push/identity/automatic cleanup and fresh gate-off/no-op.
[Checkoutservice run 51185433841](evidence/issue-3/51185433841-1/README.md) subsequently passed normal publication/identity/cleanup on the same shared runner configuration with fresh capacity.
Retained aggregate combines eleven original dispatch bundles: 11/11, complete=true, missingComponents=[]. Image publication is complete; workload/runtime acceptance and two-build concurrency remain separate. The checklist below records the
reviewed rollout/protocol; it does not authorize another cycle or imply deployment is pending.

## Configuration and downgrade audit

- `terraform/runner/main.tf` is the single active machine-type setting, a literal
  e2-standard-2. There is no machine_type variable, profile-specific default,
  workflow input or platform env setting to select e2-medium.
- The controller runs only `/workspace/terraform/runner` and filters Terraform
  environment to its existing allowlist; inherited/config TF_VAR_machine_type is
  not forwarded. The literal cannot be changed by a tfvars/env value.
- `cloudrun-controller/Dockerfile` copies `terraform/runner/*.tf`, the lockfile
  and startup script into the image. A new image is **mandatory**. Updating pins
  or editing local Terraform alone leaves the deployed old literal unchanged.
- `.dockerignore` excludes `.work`, `.env`, tfvars, state, plans and credentials.
  Build from exact tracked merged source. No override.tf, *_override.tf, tfvars or
  auto.tfvars belongs in the runner image/context. Runner state/provider caches
  do not set the configured type; a stale cached **source tree/image** can.
- Private `.work` archived sources/contexts, saved plans and old monitors/scenarios
  contain e2-medium assertions. They are historical evidence, not a rollout input.
  Preserve them, but do not reuse their contexts/plans or edit their recorded
  measurements. New acceptance monitoring must expect e2-standard-2. Synthetic
  4 GiB accounting fixtures remain valid negative/boundary tests, not overrides.

## Post-merge deployment checklist

1. After owner review/merge, verify exact remote main and every additional change.
   Record the full target SHA; preserve local changes, use a clean exact-revision
   archive/checkout instead of reset/clean or an old `.work` source snapshot.
   Confirm new main.tf literal, no override/auto-var files, unchanged other runner
   attributes, gate=false, no active capacity/runs/locks, and quota for one
   e2-standard-2 (2 CPUs), 30 GB disk and one ephemeral IP. No IAM/secrets changes.
2. Build **one new linux/amd64 controller image from that exact merged main**,
   using the existing Dockerfile/allowlisted context and provider locks. Retain
   source/build identity privately. Inspect the image's actual packaged
   `/workspace/terraform/runner/main.tf` for e2-standard-2; validate bundled root,
   pinned provider, non-root controller/health and Linux startup cleanup tests.
   Confirm no tfvars/state/credentials/override files shipped. A source checkout
   check alone does not prove the built image contains the new literal.
3. Under separate image-publication authorization, publish that verified image
   exactly once to existing Artifact Registry with a fresh commit-specific tag.
   Verify actual registry manifest digest, raw config/hash/content, linux/amd64
   and the local-image/source binding. Do not substitute a local image ID or tag
   for the registry manifest digest; do not rebuild a different image after its
   verification. Preserve the old digest as historical rollback evidence.
4. **Only after the verified registry digest exists**, prepare the final saved
   full platform plan: controller image -> new immutable registry digest, both
   APPROVED_WORKFLOW_SHA and APPROVED_TRAIL_WORKFLOW_SHA -> exact merged main,
   TRUSTED_WORKFLOWS_APPROVED=false. Keep workload pin/secret references/IAM and
   all other infrastructure unchanged. Expect Cloud Run image+environment update
   only; runner VM is a separate root and must not appear in this platform plan.
   If other changes are necessary, stop and explain. Save readable diff/checksum,
   verify fmt/validate/state/drift and obtain explicit deployment approval.
   No final saved plan is prepared by this PR or using an invented digest.
5. Under that later authorization, recheck checksum/main/drift and apply the saved
   plan. Confirm Cloud Run Ready/health 200/100% traffic, resolved **new** digest,
   both final-main pins, gate=false, empty capacity/runs/locks and canonical
   platform Terraform no-op. Reconcile only verified applied private inputs.
   The old a6e7251 image cannot qualify as an 8 GiB deployment.

## Full cartservice acceptance protocol (executed once)

There is **no repeat measurement-only cycle** in this rollout. The existing mode
remains for compatibility. After deployment, one separately authorized ordinary
acceptance run followed this protocol and is now verified by the evidence above:

1. Prepare a fresh gate-only plan false->true for deployed final main/new digest;
   verify checksum/drift and one-run scope. Under explicit full-cycle approval,
   apply and dispatch trail-supply.yml **once**, mode=acceptance, components
   profile, components=cartservice, reviewed=true, new run ID, attempt 1. No Smoke,
   measurement-only run, retry or redispatch. Recheck Docker Hub public destination
   and existing publication credentials without exposing/changing values.
2. Verify a fresh VM actually reports e2-standard-2 (machine-type metadata:
   2 guest CPUs/8192 MiB), the existing disk/network/lifecycle, one registered
   runner and build job; measure job must be skipped. Guest MemTotal need not
   equal nominal RAM. Keep real v2 memory evidence, require the unchanged
   MemAvailable guard, verified BuildKit 3072 MiB/swap=0, no OOM and dedicated
   builder cleanup before archive verification/load/push. Do not bypass a failed
   guard, resize automatically or clear cache to pass it.
3. Verify build/push, raw export/config/layer checks, loaded/pulled identity,
   registry manifest/config bytes and digest, source revision and exact-run
   request/plans/results/artifact hashes with existing production checks. Retain
   partial/failure evidence on error, never overwrite a tag or rerun. No approved
   release/full workload acceptance follows merely from successful publication.
4. Confirm automatic runner/VM/disk deletion, IP release and absent active runs/
   locks. Regardless of success/failure, prepare and apply a **fresh actual-state**
   gate-off plan within that separately authorized cycle; confirm gate=false,
   Ready/health, unchanged new digest/pins and canonical Terraform no-op. Observe
   bounded cleanup and explicitly record any orphan blocker; no manual deletion
   without separate scope. Report acceptance only after all checks actually pass.

The retained frontend/adservice/cartservice/checkoutservice/currencyservice/emailservice/loadgenerator/paymentservice/productcatalogservice/recommendationservice/shippingservice aggregate is complete 11/11, complete=true, missingComponents=[]. Any later
component result needs separate verified retention/aggregation. Issue #3 still owns all eleven
publications; two-build concurrency remains a separate required v0.2.0 track.

Earlier currencyservice acceptance and five-component coverage are recorded in [run 51363020753](evidence/issue-3/51363020753-1/README.md). One dispatch passed build/push, identity checks and automatic cleanup, followed by gate=false/Ready200/canonical no-op. At that cycle both pins used d714ce25396829447ce46ca6739741123e763bbd; controller digest stayed unchanged. Original source readiness probe was reused, not measured anew. Historical 4/11 snapshots above describe the earlier cycle; aggregate at that cycle was 5/11, complete=false. Previous handoff-fetch cause remains unknown and deliberate live Git failure-artifact acceptance remains pending. No further dispatch or complete workload/release acceptance is implied.

Recommendationservice [run 51631106128](evidence/issue-3/51631106128-1/README.md) failed during hosted handoff-fetch on c35a729, before capacity. Exit 128/category unclassified; diagnostic v2 records stdoutBytes=0, stderrBytes=49, stderrScanTruncated=false. Raw stderr is not retained, so the exact cause remains unknown. The separate 30-day artifact contains only safe failure.json; normal request upload/capacity/build/measure were skipped. No VM/disk/runner/IP was allocated, registry tag count remains zero, and no result/index/image was published. Fresh gate-off restored gate=false, Ready/200/traffic 100%, both pins c35a729, unchanged f23dcac controller digest and canonical Terraform no-op. No rerun/redispatch or IAM/secrets change. At that failed cycle, aggregate stayed **9/11, complete=false**; recommendationservice and shippingservice were pending. Observed safe v2 artifact and blocked capacity/build are verified; deliberately injected/broader failure acceptance is not claimed. No fix or prior Git cause is established.


Recommendationservice [run 51810297719](evidence/issue-3/51810297719-1/README.md) failed hosted handoff-fetch on f83fcdc, before capacity. One new dispatch, attempt 1; no retry/rerun/redispatch. Diagnostic v3 records exit 128/unclassified, stdoutBytes=0, stderrBytes=49, no truncation and stderrPrefixes=[fatal]. This is a format observation, not a cause or proof of a fix. Safe 30-day failure artifact upload succeeded; normal upload/capacity/build/measure were skipped. No capacity or application image/result/index was produced. Gate=false, Ready/200/traffic 100%, both pins f83fcdc, unchanged f23dcac controller digest and canonical no-op were restored. No capacity/runs/locks or IP usage remains; no manual deletion or IAM/secrets change. At that cycle, the earlier failure and nine-component aggregate bytes were unchanged at **9/11, complete=false**. Recommendationservice and shippingservice were pending; issue #3 remains open and bounded two-build concurrency stays separate mandatory v0.2.0 work.


Recommendationservice [run 51821903445](evidence/issue-3/51821903445-1/README.md) passed exactly one owner-authorized publication acceptance on 6a1eabd: build/push, source/plan/run references, raw manifest/config hashes and loaded/runner-pulled/operator-pulled identity verified. Automatic runner/VM/disk/IP cleanup was confirmed under the runner identity, with no remaining capacity/active runs/locks. Fresh gate-off restored gate=false, Ready/health 200/traffic 100%, both pins 6a1eabd, unchanged f23dcac controller digest and canonical no-op. Existing repository/PAT and exact-source c35a729 local benchmark were reused; no resources/guards/source policy or IAM/secrets changed. No controller rebuild/publication, Smoke, rerun/retry/redispatch or shippingservice dispatch occurred. At that cycle, ten original dispatch bundles aggregated to **10/11, complete=false**, preserving separate source/run/attempt/tooling/workflow/digest references. At that cycle, shippingservice remained pending. Historical failures 51631106128 and 51810297719 remain unchanged; success does not establish or fix their cause, and the v4 failure-artifact branch was not exercised. Issue #3 stays open; bounded two-build concurrency remains separate mandatory v0.2.0 work. Full workload/runtime acceptance and release readiness are not claimed.


Shippingservice [run 51973213629](evidence/issue-3/51973213629-1/README.md) passed exactly one owner-authorized acceptance on debaa93: build/push, raw manifest/config, source/plan/run references and loaded/runner-pulled/operator-pulled identity verified. Automatic runner/VM/disk/IP cleanup was independently observed under runner identity; capacity/active runs/locks and IP usage are zero. Fresh gate-off restored gate=false, Ready/health 200/traffic 100%, both pins debaa93, unchanged f23dcac controller digest and canonical Terraform no-op. Public shippingservice repository was created through the existing management session after manual login; PAT and IAM/secrets were unchanged. A constrained exact-source local cold probe passed; its counters are not live E2 guest measurements. No resources/guards/concurrency/source-policy/controller image changed; no Smoke, measurement-only, retry/rerun/redispatch, release/tag or downstream execution. Eleven original dispatch bundles now form **11/11, complete=true, missingComponents=[]**, preserving separate producing references and original bytes/hashes, with no common build run. This completes image publication only: full workload/runtime acceptance, downstream deployment and v0.2.0 readiness remain pending; bounded two-build concurrency is separate mandatory work. Historical failure evidence is preserved, causes remain unknown and no fix is claimed. [Issue #3 completion assessment](issue-3-completion-assessment.md) is for owner review; the issue remains open.
