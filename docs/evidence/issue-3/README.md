# Trail Supply complete image-publication evidence

Current coverage: **11/11, complete=true, missingComponents=[]**. The [complete publication set](partial-frontend-adservice/README.md) combines eleven original dispatch bundles, covering every pinned contract component. Each original dispatch retains its own source/producing run/attempt/tooling/workflow/digest and remains partial by itself; no common build run or approved release is assigned. Redis remains external.

[Productcatalogservice run 51627639775](51627639775-1/README.md) passed exactly one acceptance dispatch on `7f27115cea4ba3ee8586289b9554a622ab526183`, attempt 1: build/push, raw manifest/config, source, loaded/runner-pulled/operator-pulled identity and artifact hashes. The public repository was created after explicit owner approval through the existing management session; PAT/secrets unchanged. Cold local readiness probe counters are distinct from live guest measurements. No application workload was executed.

Gate=false, Ready/health 200/traffic 100%, both pins debaa93, unchanged f23dcac controller digest and canonical Terraform no-op. Automatic cleanup is verified for the latest successful shippingservice cycle and prior successful components. Current inventory/active runs/locks are empty. PAT and IAM/secrets are unchanged; no controller rebuild/publication or retry/redispatch.

Aggregate ID: `trail-supply-1.0.0-set-sha256-af58981a7cc3a0fe3f74a0e2c48eac130f4cf452574221ff9e57a00369a2d0f2`. Index SHA-256: `6287fe20a426d25ac04c7b4fe87131a667e748ee45c29887f8b5e2b12336f45d`. Original bytes and per-component associations are preserved; frontend legacy v1 compatibility and producer schemas are unchanged. Earlier retained verification checked 22 selected request/evidence ZIP hashes and raw registry bytes for the nine accepted images; the ten older input bundles remain unchanged; shippingservice is added. Earlier sets remain traceable through status/Git history. Full requests/logs/ZIPs/provenance, credentials, host/IP dumps and Terraform state/plans stay private.

Two components, complete workload/runtime acceptance and release readiness remain pending. Issue #3 remains open for all eleven publications; Redis stays external and bounded two-build concurrency remains separate mandatory v0.2.0 work. This is image publication acceptance; full workload/runtime or performance acceptance is not claimed. Earlier Git failure causes remain unknown; deliberate live failure-artifact acceptance is pending.

## Latest failed attempt

Recommendationservice [run 51631106128](51631106128-1/README.md) failed during hosted handoff-fetch on c35a729, before capacity. Exit 128/category unclassified; diagnostic v2 records stdoutBytes=0, stderrBytes=49, stderrScanTruncated=false. Raw stderr is not retained, so the exact cause remains unknown. The separate 30-day artifact contains only safe failure.json; normal request upload/capacity/build/measure were skipped. No VM/disk/runner/IP was allocated, registry tag count remains zero, and no result/index/image was published. Fresh gate-off restored gate=false, Ready/200/traffic 100%, both pins debaa93, unchanged f23dcac controller digest and canonical Terraform no-op. No rerun/redispatch or IAM/secrets change. Aggregate remains **9/11, complete=false**; recommendationservice and shippingservice remain pending. Observed safe v2 artifact and blocked capacity/build are verified; deliberately injected/broader failure acceptance is not claimed. No fix or prior Git cause is established.

## Historical frontend cycles

These bundles retain two separately authorized frontend cycles. They publish the
same source component, so component coverage remains **partial 1/11**, not a
complete workload. Both attempts were fresh dispatches with run_attempt=1 and
finished with gate=false, Ready/health 200 and canonical Terraform no-op.

| Observation | First cycle | Subsequent fresh-capacity cycle |
|---|---|---|
| Run | [50408381980](https://github.com/DimitryZH/ci-build-platform/actions/runs/50408381980) | [50694286565](https://github.com/DimitryZH/ci-build-platform/actions/runs/50694286565) |
| Tooling/workflow revision | `939580a50752b4329c4a6b18a426830af76faae4` | `5e4d56f80ce7b5d12158460e60ae642b1ab32ca1` |
| Source revision | `e6a3be1aedebbca3573e7811bda8ceeb7f986c29` | Same source revision |
| VM / disk / runner numeric IDs | `6092042389479227633` / `6788681338951565553` / `26` | `6655093686948715924` / `6276355460673428884` / `27` |
| Automatic cleanup | VM/disk absent, runner deregistered, IP usage zero, locks absent | Same checks, distinct identities |
| Durable summary | [status](50408381980-1/status.json) | [status](50694286565-1/status.json) |
| Producer result | [frontend.result.json](50408381980-1/frontend.result.json) | [frontend.result.json](50694286565-1/frontend.result.json) |
| Producer index | [publication-index.json](50408381980-1/publication-index.json) | [publication-index.json](50694286565-1/publication-index.json) |

Both destinations are `docker.io/dmitryzhuravlev/trail-supply-frontend`, with
separate source/run/attempt tags recorded in each result.

- Run 50408381980 registry manifest: `sha256:f33228af37ecbfc25ede57746a511e01ccf430bcba56e5085e7b1bcb047364f5`.
- Run 50694286565 registry manifest: `sha256:217f9928bc9c0adf00d608c523b3f871b58a6219d69996f92c75690e52af0987`.

### Retained frontend records and verification

Each directory contains original producer result/index, selected/full plans,
release record, raw export manifest/config and independently fetched raw registry
manifest. Their bytes are preserved so SHA-256 and the index's relative path/hash
associations can be rechecked. `status.json.retainedFiles` records each retained
file hash. The two snapshot directories disable Git text normalization for JSON
so Windows/Linux checkouts preserve the hashed bytes. The registry manifest hash equals result.image.manifestDigest; its
config digest equals the raw export-config hash and result.image.configDigest.
Registry config bytes were independently fetched and matched those export bytes.
Full plans describe expected inputs for eleven components; they are not evidence
of publication of the ten unbuilt components.

`request-reference.json` is a curated identity/selection projection, not the
original request envelope. It records the original request hash; the original
full request and downloaded ZIP stay private. `buildx-identity.json` retains only
allowlisted digest/descriptor fields, omitting provenance/environment dumps.
All four downloaded request/evidence ZIP hashes matched GitHub artifact metadata;
archive IDs and reported digests are retained in the summaries. GitHub artifacts
have finite retention, so the retained JSON subset remains available separately.

Independent immutable pulls verified platform, OCI source label, full config and
ordered rootfs chain. Containerd runner IDs were manifest digests; the operator's
classic store reported config IDs and added absent defaults User="" and
Cmd/Volumes/OnBuild=null. Only those defaults were normalized for inspect comparison;
raw config bytes were compared exactly. Config and manifest identities remain
separate, and no byte-identical rebuild guarantee is claimed.

Lifecycle summaries record read-only API observations: automatic deletion completed
under runner identity, captured VM/disk absent, zero runner registrations and
external address usage, and absent locks. Raw cloud responses, resource URLs,
startup metadata, logs, state/tfplans, credentials and full Buildx environment are
not published. These summaries are not signatures or approved-release provenance.

### Limits and historical failure

[Run 50676310478](50676310478-1/status.json) failed between the two successful
cycles before capacity, retaining only CalledProcessError. Its exact Git cause
remains unknown; the later successful cycle does not establish that cause or a
specific fix. The new Git failure-artifact step was skipped on success; deliberate
live acceptance of that failure branch remains pending. No rerun or automatic
dispatch is implied by these records.

Issue #3 still requires publication of all eleven source components. Complete
workload/runtime acceptance and a release are not claimed. Bounded two-build
concurrency remains a separate mandatory v0.2.0 track.


Recommendationservice [run 51810297719](51810297719-1/README.md) failed hosted handoff-fetch on f83fcdc, before capacity. One new dispatch, attempt 1; no retry/rerun/redispatch. Diagnostic v3 records exit 128/unclassified, stdoutBytes=0, stderrBytes=49, no truncation and stderrPrefixes=[fatal]. This is a format observation, not a cause or proof of a fix. Safe 30-day failure artifact upload succeeded; normal upload/capacity/build/measure were skipped. No capacity or application image/result/index was produced. Gate=false, Ready/200/traffic 100%, both pins debaa93, unchanged f23dcac controller digest and canonical no-op were restored. No capacity/runs/locks or IP usage remains; no manual deletion or IAM/secrets change. Original historical failure and nine-component aggregate bytes remain unchanged at **9/11, complete=false**. Recommendationservice and shippingservice remain pending; issue #3 remains open and bounded two-build concurrency stays separate mandatory v0.2.0 work.

Recommendationservice [run 51821903445](51821903445-1/README.md) passed exactly one owner-authorized publication acceptance on 6a1eabd: build/push, source/plan/run references, raw manifest/config hashes and loaded/runner-pulled/operator-pulled identity verified. Automatic runner/VM/disk/IP cleanup was confirmed under the runner identity, with no remaining capacity/active runs/locks. Fresh gate-off restored gate=false, Ready/health 200/traffic 100%, both pins debaa93, unchanged f23dcac controller digest and canonical no-op. Existing repository/PAT and exact-source c35a729 local benchmark were reused; no resources/guards/source policy or IAM/secrets changed. No controller rebuild/publication, Smoke, rerun/retry/redispatch or shippingservice dispatch occurred. At that cycle, ten original dispatch bundles aggregated to **10/11, complete=false**, preserving separate source/run/attempt/tooling/workflow/digest references. At that cycle, shippingservice remained pending. Historical failures 51631106128 and 51810297719 remain unchanged; success does not establish or fix their cause, and the v4 failure-artifact branch was not exercised. Issue #3 stays open; bounded two-build concurrency remains separate mandatory v0.2.0 work. Full workload/runtime acceptance and release readiness are not claimed.

Shippingservice [run 51973213629](51973213629-1/README.md) passed exactly one owner-authorized acceptance on debaa93: build/push, raw manifest/config, source/plan/run references and loaded/runner-pulled/operator-pulled identity verified. Automatic runner/VM/disk/IP cleanup was independently observed under runner identity; capacity/active runs/locks and IP usage are zero. Fresh gate-off restored gate=false, Ready/health 200/traffic 100%, both pins debaa93, unchanged f23dcac controller digest and canonical Terraform no-op. Public shippingservice repository was created through the existing management session after manual login; PAT and IAM/secrets were unchanged. A constrained exact-source local cold probe passed; its counters are not live E2 guest measurements. No resources/guards/concurrency/source-policy/controller image changed; no Smoke, measurement-only, retry/rerun/redispatch, release/tag or downstream execution. Eleven original dispatch bundles now form **11/11, complete=true, missingComponents=[]**, preserving separate producing references and original bytes/hashes, with no common build run. This completes image publication only: full workload/runtime acceptance, downstream deployment and v0.2.0 readiness remain pending; bounded two-build concurrency is separate mandatory work. Historical failure evidence is preserved, causes remain unknown and no fix is claimed. [Issue #3 completion assessment](../../issue-3-completion-assessment.md) is for owner review; the issue remains open.
