# Safe Git failure diagnostics

New failures raised by the shared Git wrapper retain additive v2 metadata in
`failure.json.git`. The fixed exception/CLI message still contains only the
allowlisted stage, exit code and category. No command, URL/path/ref, credentials,
headers, environment or raw stdout/stderr is retained in these diagnostics.

| Field | Meaning |
|---|---|
| `stage`, `exitCode`, `category` | Existing fields and category precedence, unchanged. Categories are hints, not established causes. |
| `diagnosticVersion` | `2` for new wrapper-generated failures with capture metadata. |
| `stdoutBytes` | Length of captured bytes; `0` for empty bytes, `null` if unavailable or not exact `bytes`. |
| `stderrBytes` | Same semantics for stderr; never an inferred or encoded string length. |
| `stderrScanTruncated` | `false` through 16384 stderr bytes; `true` above that size, when the middle is omitted. `null` if stderr bytes are unavailable. |

Only exact `bytes` captures are measured/classified. Unexpected capture types are
left unknown without string conversion or calling their length methods. The
classifier still inspects full stderr through 16384 bytes, otherwise separate
first/last 8192-byte windows. Windows are not joined; omitted markers do not become
matches. Stdout is counted, not classified. No new speculative markers/categories,
extra Git commands, fetches, retries or source-policy bypasses are introduced.

For `OSError`, exitCode remains null and category remains process-unavailable;
all capture observations are null. Original exception rendering remains suppressed
with `from None`. The existing failure writer serializes only the safe details;
the existing separate artifact upload still contains only failure.json. A failed
request cannot proceed to normal payload creation, capacity or build.

## Compatibility and the failed currencyservice cycle

Existing three-argument `GitError(stage, code, category)` callers preserve their
original three-field details and fixed message. Explicit capture keywords opt
into v2; the shared wrapper supplies them for subprocess/spawn failures. Existing
v1 artifacts are not rewritten, backfilled or assigned zero/false observations.
Normal request/profile/controller wire, producer results and publication-index
schemas are unchanged. No controller-image rebuild is required by this CI-module
change; later workflow-pin updates still need reviewed merged main and explicit
deployment authorization.

[Run 51351065610](https://github.com/DimitryZH/ci-build-platform/actions/runs/51351065610)
failed in hosted handoff-fetch, exit128/category unclassified, before capacity;
build/measure were skipped. Its artifact/logs do not contain original Git output,
capture lengths or scan-omission metadata. Those observations remain unknown.
V2 can distinguish capture states in a future failure; it does not establish or
fix that run's cause. Do not infer authentication, network, ref or memory failure
from unclassified or from the exit code alone.

After owner-merged PR #22, currencyservice run 51363020753 passed one separately authorized acceptance on d714ce2. At that cycle both runtime pins used that revision, controller image stayed unchanged and gate=false/no-op was restored; retained coverage was partial 5/11, complete=false. Success does not establish the old failure cause or a fix. The failure-artifact branch was skipped; deliberate live diagnostic failure acceptance remains pending. No automatic rerun/redispatch is authorized. Issue #3 still covers all eleven publications; two-build concurrency remains separate v0.2.0 work.

Current emailservice [run 51436501366](evidence/issue-3/51436501366-1/README.md) passed one ordinary acceptance with build/push, identity verification and automatic cleanup. Final gate=false, Ready/200, both pins d6340e1, unchanged controller digest and canonical Terraform no-op. Current aggregate is **6/11, complete=false**; earlier 5/11 observations above are historical. No controller rebuild, IAM/secrets changes or retry/redispatch. Previous Git failure causes remain unknown and deliberate live failure-artifact acceptance remains pending. Five components still require acceptance; no full workload/runtime acceptance or release readiness is claimed.
