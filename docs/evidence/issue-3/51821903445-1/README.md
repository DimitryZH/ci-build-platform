# Recommendationservice publication acceptance

[Run 51821903445](https://github.com/DimitryZH/ci-build-platform/actions/runs/51821903445) passed exactly one new dispatch, attempt 1,
on `6a1eabd576978f0a4f8fab6e49e47ec5f043b36b`. Source revision is
`e6a3be1aedebbca3573e7811bda8ceeb7f986c29`. Existing public repository/PAT and exact-source
local readiness benchmark were reused; no repository/secret/resource change.

Published image: `docker.io/dmitryzhuravlev/trail-supply-recommendationservice@sha256:dd19c657a22aaa30e2cb1dbacf7975980520fcc9b168400e7b433d788c71946d`.
Build/push, source/plan/request/build producing references, raw export/registry
manifest and config bytes, loaded/runner-pulled/operator-pulled identity and ZIP
hashes were independently checked. Original result, plans, release record and
manifest/config bytes are retained; request/Buildx summaries are projections.
The original dispatch index remains **partial 1/11, complete=false**.

Automatic runner/VM/boot-disk removal and IP release were verified; no remaining
capacity/active runs/locks or manual deletion. Fresh gate-off restored false,
Ready/health 200/traffic 100%, both pins `6a1eabd576978f0a4f8fab6e49e47ec5f043b36b`,
controller digest `sha256:f23dcacdcc114d6e549d25f5d7eee194ce9f9c54cae3a596943624865e21efdf`
and canonical Terraform no-op. IAM/secrets unchanged; no new controller image,
Smoke, measurement job, rerun/retry/redispatch or shippingservice dispatch.

The [aggregate](../partial-frontend-adservice/README.md) uses this standalone
bundle plus the nine original component bundles: **10/11, complete=false**.
No common build run or approved release is assigned. Historical failures
[51631106128](../51631106128-1/README.md) and
[51810297719](../51810297719-1/README.md) are unchanged; success does not establish
their cause or prove a fix. V4 failure-artifact acceptance remains pending.

The c35a729 constrained local benchmark is reused for unchanged source/plan,
producer and runner inputs; counters are not actual E2 guest measurements.
The operator's local Docker engine was initially stopped and was started for
read-only digest-pull verification; the application workflow/build was not
repeated. Existing exact-merged-code offline results (78 passed with pinned
source) are reused. Fresh offline aggregation/hash/sanitization checks cover
this evidence change. Raw requests/logs/ZIPs, host/IP/credentials, state/plans and
full Buildx provenance stay private. Metadata is not signed provenance; no
byte-identical rebuild, workload/runtime or release acceptance is claimed.
