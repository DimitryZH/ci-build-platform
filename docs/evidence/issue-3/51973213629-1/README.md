# Shippingservice publication acceptance

[Run 51973213629](https://github.com/DimitryZH/ci-build-platform/actions/runs/51973213629) passed exactly one new dispatch, attempt 1,
on `debaa9308f78bb46060dd2597135397f6f0c402a`. Pinned source is `e6a3be1aedebbca3573e7811bda8ceeb7f986c29`.
Published image: `docker.io/dmitryzhuravlev/trail-supply-shippingservice@sha256:3ec0245e06af3f527a2568c4a5444c928436dc9a477360f59df51fdd87f53abc`.

Original result, dispatch index, selected/full plans, source release and raw
export/registry manifest/config bytes are retained. Request and Buildx identity
files are safe projections. Build/push, source/producing references, artifact ZIP
hashes, raw bytes and loaded/runner-pulled/operator-pulled identity were verified.
The original single-component dispatch remains **partial 1/11, complete=false**;
the separate [aggregate](../partial-frontend-adservice/README.md) is complete
**11/11, complete=true, missingComponents=[]**, from eleven original dispatches.
There is no invented common build run. Frontend legacy v1 stays compatible.

Automatic runner/VM/auto-delete disk removal and IP release were independently
observed under runner identity, with zero capacity/active runs/locks and no manual
deletion. Fresh actual-state gate-off restored false, Ready/health 200/traffic
100%, both pins `debaa9308f78bb46060dd2597135397f6f0c402a`, unchanged controller digest
`sha256:f23dcacdcc114d6e549d25f5d7eee194ce9f9c54cae3a596943624865e21efdf`
and canonical Terraform no-op. Pins-only and gate-only saved plans had checksum,
main/state/drift/equivalent-diff checks before apply. IAM/secrets unchanged.

The public Docker Hub destination was created via existing management UI session
after owner manual login; existing PAT pull/push was verified without changes.
The exact-source local cold benchmark used 2 CPU/6 GiB/swap0; build/export/load
identity passed with builder cleanup. This local evidence is not an E2 guest or
pd-standard timing measurement. Focused offline readiness: 21 passed, no skips,
with pinned source; actionlint passed. No new controller image, resources/guards,
source policy, Smoke, measurement-only, retry/rerun/redispatch, release/tag or
downstream dispatch/deployment. Historical failed cycles remain unchanged; their
causes are not established or fixed by this success. V4 failure-path validation
was not exercised by this successful request.

11/11 establishes image publication only. Workload/runtime and downstream release
acceptance are separate; two-build concurrency is required separately for v0.2.0.
The [issue #3 assessment](../../../issue-3-completion-assessment.md) is for owner
review, with no automatic issue closure/review/merge. Raw requests/logs/ZIPs,
credentials, host/IP data, Terraform plans/state and full provenance stay private;
metadata is not signed provenance or a reproducible rebuild guarantee.
