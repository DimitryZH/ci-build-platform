# Safe Git failure diagnostics

New failures raised by the shared Git wrapper retain additive v3 metadata in
`failure.json.git`. The fixed exception/CLI message still contains only the
allowlisted stage, exit code and category. No command, URL/path/ref, credentials,
headers, environment or raw stdout/stderr is retained in these diagnostics.

| Field | Meaning |
|---|---|
| `stage`, `exitCode`, `category` | Existing fields and category precedence, unchanged. Categories are hints, not established causes. |
| `diagnosticVersion` | `3` for new wrapper-generated failures; historical v1/v2 records remain unchanged. |
| `stderrPrefixes` | Sorted unique labels from `error`, `fatal`, `remote`; `[]` for empty/no match, `null` for unavailable/non-exact bytes. Formatting hints only, not cause or server/client attribution. |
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
original three-field details and fixed message. Explicit capture keywords retain
v2; the shared wrapper additionally opts into v3 prefix observations for
subprocess/spawn failures. Existing v1/v2 artifacts are not rewritten, backfilled
or assigned zero/false observations.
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

Current productcatalogservice [run 51627639775](evidence/issue-3/51627639775-1/README.md) passed one publication acceptance. Gate=false, Ready/health 200/traffic 100%, both pins 7f27115, unchanged f23dcac controller digest and canonical Terraform no-op. Automatic runner/VM/disk/IP cleanup was verified; capacity/active runs/locks are absent. PAT and IAM/secrets are unchanged; no controller rebuild/publication or retry/redispatch. Current aggregate is **9/11, complete=false**. Two components, complete workload/runtime acceptance and release readiness remain pending. Issue #3 remains open for all eleven publications; Redis stays external and bounded two-build concurrency remains separate mandatory v0.2.0 work. This is image publication acceptance; full workload/runtime or performance acceptance is not claimed. Earlier Git failure causes remain unknown; deliberate live failure-artifact acceptance is pending.

## V3 bounded format observations

Only literal lowercase ASCII `fatal:`, `error:` and `remote:` at the original
start or immediately after LF are recognized. The same full/first-last windows
are used. The tail-window boundary is accepted only when the preceding original
byte is LF; windows are never joined. No ANSI stripping, case normalization,
arbitrary excerpts or output hashes are added. Labels may originate in untrusted
remote output and do not identify the responsible system or establish a cause.

Recommendationservice run 51631106128 reported v2 exit 128/unclassified at
handoff-fetch, stdoutBytes=0, stderrBytes=49 and stderrScanTruncated=false.
All captured stderr was scanned; no existing category marker matched. Raw stderr
was not retained, so neither its prefixes nor the failure cause can be recovered.
V3 improves future observations only; no cause or fix is established. Coverage
remains partial 9/11, complete=false. Live v3 acceptance remains pending.
This change does not update runtime pins or open the gate.
