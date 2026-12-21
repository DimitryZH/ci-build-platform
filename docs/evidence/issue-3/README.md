# Trail Supply partial publication evidence

Current retained coverage is **frontend + adservice, 2/11, complete=false**. The [partial aggregate](partial-frontend-adservice/README.md) combines exactly frontend [50694286565](50694286565-1/status.json) and adservice [50847413260](50847413260-1/status.json). Each original dispatch index still represents one component (1/11); their aggregate represents two, not a common build run. Source/release/contract/full-plan/platform agree; producing run/attempt/tooling identities remain distinct.

Aggregate ID: `trail-supply-1.0.0-set-sha256-ff5a95a00d059d2ef46661253aa5667bc7d4a37433b65c9eef699fad9f7f329c`. Index SHA-256: `a893b0ba70d7bb7003de5aecb65482c87d36eaa618f584336efb95f53364f8c7`.

Adservice run [50847413260](https://github.com/DimitryZH/ci-build-platform/actions/runs/50847413260) used one dispatch/attempt 1 on `ce81cd9`. Its [original result](50847413260-1/adservice.result.json), [v2 dispatch index](50847413260-1/publication-index.json), plans and raw export/registry bytes are retained. Manifest: `sha256:d40f8f1ca5c1ff0ad323b83880ab77547a74ec6d65476f2900067c645fc6b694`. Raw manifest/config and loaded/runner-pulled/operator-pulled identities passed the production comparator. Automatic runner/VM/disk deletion, IP release and absent locks were verified; a fresh gate-off plan restored gate=false, Ready/health 200 and canonical Terraform no-op. Current controller digest remains `sha256:a6e7251fc8ee97767b87b48eebeebe1b6305ed4d39e079d94a2359e2856188a7`, both approvals at `ce81cd9`.

New adservice evidence uses the same raw-byte/allowlist retention policy as the earlier frontend snapshots. Request-reference and buildx-identity are curated projections; original request/evidence ZIP hashes match GitHub metadata and are recorded in status.json. Curated status schema is evidenceVersion=3 at the overall/set level; producer metadata versions and original bytes are unchanged.

[Fresh registry revalidation](partial-frontend-adservice/registry-revalidation.json) compared both existing tag/digest manifest and raw config bytes using read-only GETs. No new run, image pull/build/push or infrastructure operation was performed for this evidence PR. Nine components are missing; complete workload/runtime acceptance and release readiness remain pending. Issue #3 remains open; concurrency remains separate mandatory v0.2.0 work.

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
