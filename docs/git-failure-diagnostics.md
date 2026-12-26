# Safe Git failure diagnostics

New failures raised by the shared Git wrapper retain additive v4 metadata in
`failure.json.git`. The fixed exception/CLI message still contains only the
allowlisted stage, exit code and category. No command, URL/path/ref, credentials,
headers, environment or raw stdout/stderr is retained in these diagnostics.

| Field | Meaning |
|---|---|
| `stage`, `exitCode`, `category` | Existing fields and category precedence, unchanged. Categories are hints, not established causes. |
| `diagnosticVersion` | `4` for new wrapper-generated failures; historical v1/v2/v3 records remain unchanged. |
| `stderrPrefixes` | Sorted unique labels from `error`, `fatal`, `remote`; `[]` for empty/no match, `null` for unavailable/non-exact bytes. Formatting hints only, not cause or server/client attribution. |
| `stderrMessageIds` | Sorted unique closed message-family IDs; `[]` for empty/no recognized template, `null` for unavailable/non-exact bytes. Hints only, not causes. |
| `stdoutBytes` | Length of captured bytes; `0` for empty bytes, `null` if unavailable or not exact `bytes`. |
| `stderrBytes` | Same semantics for stderr; never an inferred or encoded string length. |
| `stderrScanTruncated` | `false` through 16384 stderr bytes; `true` above that size, when the middle is omitted. `null` if stderr bytes are unavailable. |

Only exact `bytes` captures are measured/classified. Unexpected capture types are
left unknown without string conversion or calling their length methods. The
classifier still inspects full stderr through 16384 bytes, otherwise separate
first/last 8192-byte windows. Windows are not joined; omitted markers do not become
matches. Stdout is counted, not classified. Category markers/precedence are
unchanged; v4 message-family matching is separate. No extra Git commands, fetches,
retries or source-policy bypasses are introduced.

For `OSError`, exitCode remains null and category remains process-unavailable;
all capture observations are null. Original exception rendering remains suppressed
with `from None`. The existing failure writer serializes only the safe details;
the existing separate artifact upload still contains only failure.json. A failed
request cannot proceed to normal payload creation, capacity or build.

## Compatibility and the failed currencyservice cycle

Existing three-argument `GitError(stage, code, category)` callers preserve their
original three-field details and fixed message. Explicit capture keywords retain
v2; `include_prefixes=True` retains v3 prefix observations. The shared wrapper
opts into v4 message IDs and prefix observations for subprocess/spawn failures.
Existing v1/v2/v3 artifacts are not rewritten, backfilled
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

Recommendationservice [run 51631106128](evidence/issue-3/51631106128-1/README.md) failed during hosted handoff-fetch on c35a729, before capacity. Exit 128/category unclassified; diagnostic v2 records stdoutBytes=0, stderrBytes=49, stderrScanTruncated=false. Raw stderr is not retained, so the exact cause remains unknown. The separate 30-day artifact contains only safe failure.json; normal request upload/capacity/build/measure were skipped. No VM/disk/runner/IP was allocated, registry tag count remains zero, and no result/index/image was published. Fresh gate-off restored gate=false, Ready/200/traffic 100%, both pins c35a729, unchanged f23dcac controller digest and canonical Terraform no-op. No rerun/redispatch or IAM/secrets change. Aggregate remains **9/11, complete=false**; recommendationservice and shippingservice remain pending. Observed safe v2 artifact and blocked capacity/build are verified; deliberately injected/broader failure acceptance is not claimed. No fix or prior Git cause is established.

## V3 bounded format observations

Only literal lowercase ASCII `fatal:`, `error:` and `remote:` at the original
start or immediately after LF are recognized. The same full/first-last windows
are used. The original byte before the captured label (`match.start(1)`) must be LF
unless the label starts the original capture. An LF at the first byte of a tail
window is a valid boundary for the following label; a label at a false window
boundary is rejected. Windows are never joined. No ANSI stripping, case normalization,
arbitrary excerpts or output hashes are added. Labels may originate in untrusted
remote output and do not identify the responsible system or establish a cause.

Recommendationservice run 51631106128 reported v2 exit 128/unclassified at
handoff-fetch, stdoutBytes=0, stderrBytes=49 and stderrScanTruncated=false.
All captured stderr was scanned; no existing category marker matched. Raw stderr
was not retained, so neither its prefixes nor the failure cause can be recovered.
V3 improves future observations only; no cause or fix is established. Coverage
remains partial 9/11, complete=false. Broad/deliberately injected live v3 failure acceptance remains pending; the subsequent observed failure path is recorded below.
This change does not update runtime pins or open the gate.


Recommendationservice [run 51810297719](evidence/issue-3/51810297719-1/README.md) failed hosted handoff-fetch on f83fcdc, before capacity. One new dispatch, attempt 1; no retry/rerun/redispatch. Diagnostic v3 records exit 128/unclassified, stdoutBytes=0, stderrBytes=49, no truncation and stderrPrefixes=[fatal]. This is a format observation, not a cause or proof of a fix. Safe 30-day failure artifact upload succeeded; normal upload/capacity/build/measure were skipped. No capacity or application image/result/index was produced. Gate=false, Ready/200/traffic 100%, both pins f83fcdc, unchanged f23dcac controller digest and canonical no-op were restored. No capacity/runs/locks or IP usage remains; no manual deletion or IAM/secrets change. Original historical failure and nine-component aggregate bytes remain unchanged at **9/11, complete=false**. Recommendationservice and shippingservice remain pending; issue #3 remains open and bounded two-build concurrency stays separate mandatory v0.2.0 work.

## V4 closed message-family observations

The shared wrapper now adds `stderrMessageIds` without changing category
precedence, the fixed message or exception suppression. Only these literal,
case-sensitive ASCII prefixes at the original capture start or after LF match:

| Literal Git message prefix (not exported) | Exported ID |
|---|---|
| `fatal: unable to access ` (trailing ASCII space required) | `url-access-failed` |
| `fatal: Could not read from remote repository.` | `remote-read-failed` |
| `fatal: fetch-pack: invalid index-pack output` | `pack-output-invalid` |

IDs are sorted and deduplicated. Matching uses complete stderr through 16384
bytes, otherwise separate first/last 8192-byte windows. The original byte before
the captured template must be LF unless its offset is zero. A leading LF inside
a tail window is valid even when its predecessor is not LF; a false window edge
is rejected. Templates must fit entirely inside one scanned window. Omitted
middle bytes and disconnected fragments are never joined into a match.

No arbitrary suffix, command, URL/path/ref, headers, environment, stdout/stderr
text, output hashes, ANSI normalization or extra Git commands are added. Prefix
matches deliberately do not classify the suffix. IDs identify message families
only; remotely controlled text can mimic them. They do not establish a root
cause, client/server attribution or remediation. Unknown messages remain
unknown and v4 may still report an empty ID list.

[Run 51810297719](https://github.com/DimitryZH/ci-build-platform/actions/runs/51810297719)
on f83fcdc failed hosted handoff-fetch before capacity. V3 retained exit 128,
unclassified, stdoutBytes=0, stderrBytes=49, no truncation and prefix fatal.
Raw stderr was not retained; none of the proposed v4 templates is established
for that run. V4 cannot backfill its message IDs or establish equivalence to
historical run 51631106128. No cause or fix is claimed.

Request/profile/controller wire and publication schemas remain unchanged. The
failure artifact still contains only safe failure.json, and a failed request
cannot proceed to payload/capacity/build. No workflow/controller image change
or rebuild is required. Gate stays false and runtime pins are not changed here.
Live v4 validation remains pending; coverage stays 9/11, complete=false.


Recommendationservice [run 51821903445](evidence/issue-3/51821903445-1/README.md) passed exactly one owner-authorized publication acceptance on 6a1eabd: build/push, source/plan/run references, raw manifest/config hashes and loaded/runner-pulled/operator-pulled identity verified. Automatic runner/VM/disk/IP cleanup was confirmed under the runner identity, with no remaining capacity/active runs/locks. Fresh gate-off restored gate=false, Ready/health 200/traffic 100%, both pins 6a1eabd, unchanged f23dcac controller digest and canonical no-op. Existing repository/PAT and exact-source c35a729 local benchmark were reused; no resources/guards/source policy or IAM/secrets changed. No controller rebuild/publication, Smoke, rerun/retry/redispatch or shippingservice dispatch occurred. At that cycle, ten original dispatch bundles aggregated to **10/11, complete=false**, preserving separate source/run/attempt/tooling/workflow/digest references. At that cycle, shippingservice remained pending. Historical failures 51631106128 and 51810297719 remain unchanged; success does not establish or fix their cause, and the v4 failure-artifact branch was not exercised. Issue #3 stays open; bounded two-build concurrency remains separate mandatory v0.2.0 work. Full workload/runtime acceptance and release readiness are not claimed.


Shippingservice [run 51973213629](evidence/issue-3/51973213629-1/README.md) passed exactly one owner-authorized acceptance on debaa93: build/push, raw manifest/config, source/plan/run references and loaded/runner-pulled/operator-pulled identity verified. Automatic runner/VM/disk/IP cleanup was independently observed under runner identity; capacity/active runs/locks and IP usage are zero. Fresh gate-off restored gate=false, Ready/health 200/traffic 100%, both pins debaa93, unchanged f23dcac controller digest and canonical Terraform no-op. Public shippingservice repository was created through the existing management session after manual login; PAT and IAM/secrets were unchanged. A constrained exact-source local cold probe passed; its counters are not live E2 guest measurements. No resources/guards/concurrency/source-policy/controller image changed; no Smoke, measurement-only, retry/rerun/redispatch, release/tag or downstream execution. Eleven original dispatch bundles now form **11/11, complete=true, missingComponents=[]**, preserving separate producing references and original bytes/hashes, with no common build run. This completes image publication only: full workload/runtime acceptance, downstream deployment and v0.2.0 readiness remain pending; bounded two-build concurrency is separate mandatory work. Historical failure evidence is preserved, causes remain unknown and no fix is claimed. [Issue #3 completion assessment](issue-3-completion-assessment.md) is for owner review; the issue remains open.
