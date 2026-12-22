# Trail Supply partial publication evidence

Current retained coverage: **frontend + adservice + cartservice + checkoutservice, 4/11, complete=false**. The [existing aggregate](partial-frontend-adservice/README.md) combines frontend 50694286565, adservice 50847413260, cartservice 51155762016 and [checkoutservice 51185433841](51185433841-1/README.md). Every original dispatch index remains partial 1/11. Each component retains its own run/attempt/tooling/workflow reference; no common build run is assigned. Source/release/contract/full-plan/platform agree.

Aggregate ID: `trail-supply-1.0.0-set-sha256-b32b3401aeac8188647b17a6501b555f2b6aadc8baabb920816cd7e0ca048f22`. Index SHA-256: `dc82f6f2642abf68a3b8e5c2f6dab6f054dd3f6c213f1138db09ee020dae60c8`. The stable aggregate path is preserved; previous 3/11 and 2/11 identities remain documented and available in Git. The first historical frontend run is not duplicated as another component.

Checkoutservice used one acceptance dispatch on c2e6a77, attempt 1, unchanged shared e2-standard-2 runner. Its public destination was created through the authorized Docker Hub management session; existing PAT/secrets were unchanged. A cold local 2-CPU/6-GiB/swap=0 probe passed in 106.19 s with 1.74 GiB peak and 1.82 GiB conservative storage, no OOM. Those are local readiness measurements, not live E2/free-disk/pd-standard counters or new production guards. The ordinary live build/push, source/raw manifest/config, loaded/runner-pulled/operator-pulled identity and exact artifact hashes passed. Automatic runner/VM/disk/IP cleanup was verified. See [status](51185433841-1/status.json), [original result](51185433841-1/checkoutservice.result.json) and [safe probe](51185433841-1/benchmark-readiness.json).

Fresh actual-state gate-off restored **gate=false**, Ready/health 200/traffic 100% and canonical Terraform no-op. Controller digest remains `sha256:f23dcacdcc114d6e549d25f5d7eee194ce9f9c54cae3a596943624865e21efdf`; both pins remain `c2e6a7739c67d5e639ca2c67f8fd1cace4f6ca2b`. IAM/secrets unchanged. No rerun/redispatch or controller rebuild/publication occurred.

Cartservice's [accepted memory-v2 record](51155762016-1/cartservice.memory-budget.json) remains unchanged, with 7070.45 MiB available, BuildKit 3072 MiB/swap=0, peak at cap, one pressure max event and zero OOM. That cartservice-only guard does not apply to checkoutservice; its producer path was not changed. Older cycle summaries preserve their original pins/digests and coverage snapshots.

Original producer JSON bytes and per-file associations are unchanged. Curated root/set/cycle status uses evidenceVersion=3; producer schemas are unchanged. Request-reference/buildx-identity publish only allowlisted projections. ZIP digests match recorded GitHub metadata; full requests/ZIPs/logs/provenance, host/IP dumps, credentials and state/plans remain private. [Registry revalidation](partial-frontend-adservice/registry-revalidation.json) used only GETs after the accepted cycle; assembly did not repeat publication. Seven components, complete workload/runtime acceptance and release readiness remain pending. Issue #3 stays open; concurrency is separate mandatory v0.2.0 work.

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
