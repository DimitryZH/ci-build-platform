# Partial frontend + adservice publication set

**2/11, complete=false.** This offline assembly combines two original dispatch bundles, not a new build run, release or full-workload acceptance.

- Publication-set identity: `trail-supply-1.0.0-set-sha256-ff5a95a00d059d2ef46661253aa5667bc7d4a37433b65c9eef699fad9f7f329c`.
- Index: [publication-index.json](publication-index.json), SHA-256 `a893b0ba70d7bb7003de5aecb65482c87d36eaa618f584336efb95f53364f8c7`.
- Schema: publicationIndexVersion=2, indexKind=publication-set; publicationSetIdentityVersion=1.
- Shared source: `e6a3be1aedebbca3573e7811bda8ceeb7f986c29`, linux/amd64, source version 1.0.0.
- Missing components: `cartservice`, `checkoutservice`, `currencyservice`, `emailservice`, `loadgenerator`, `paymentservice`, `productcatalogservice`, `recommendationservice`, `shippingservice`.

| Component | Producing run / attempt | Tooling and workflow revision | Manifest digest |
|---|---|---|---|
| adservice | [50847413260](https://github.com/DimitryZH/ci-build-platform/actions/runs/50847413260) / 1 | `ce81cd923ae7e46a3bbeab3b94c26e59c67b83ca` | `sha256:d40f8f1ca5c1ff0ad323b83880ab77547a74ec6d65476f2900067c645fc6b694` |
| frontend | [50694286565](https://github.com/DimitryZH/ci-build-platform/actions/runs/50694286565) / 1 | `5e4d56f80ce7b5d12158460e60ae642b1ab32ca1` | `sha256:217f9928bc9c0adf00d608c523b3f871b58a6219d69996f92c75690e52af0987` |

## Retained associations

`results[].path` and `selectionPlan.path` reference real original bytes under content-addressed `bundles/<original-index-sha256>/`. Each original dispatch index, component result, selected/full plan, release record and raw manifest/config remains available. No result or original index was rewritten; the legacy frontend v1 index is imported alongside the adservice v2 dispatch index. Frontend's independently retained legacy registry-manifest.json is checked without adding fields to its original result. Both registryManifestRetained flags are true.

There is no aggregate request/build run. Per-component request/build references preserve frontend tooling `5e4d56f` and adservice tooling `ce81cd9`; they do not need to be identical. The source/release/contract/full-plan/platform policy must be identical and is checked. Do not include frontend 50408381980 as another aggregate input: it duplicates the same component, although its separate historical cycle remains retained.

## Reproduction and validation

From the repository root, choose a new output directory:

```text
python -B -m ci.trail_supply aggregate --bundle docs/evidence/issue-3/50694286565-1 --bundle docs/evidence/issue-3/50847413260-1 --output <new-output-directory>
```

The resulting index bytes and set ID must match this set, irrespective of input order/output directory. The set ID hashes the self-contained publicationSetIdentity basis and original result hashes; it is not a signature or approved release ID. Relative file paths/hashes are verified, and --require-complete must reject this partial input without output. All JSON snapshots disable Git text normalization so retained raw bytes survive Windows/Linux checkouts.

Validation passed: deterministic rebuild in both input orders, all relative SHA-256 associations, partial/duplicate rejection, four selected original ZIP hashes, public allowlist/credential scan, and 12 component offline tests. The full implementation suite was not rerun for this evidence-only change.

[status.json](status.json) records JSON file hashes and producing references. [registry-revalidation.json](registry-revalidation.json) records fresh read-only tag/digest/raw-config GET comparisons for both images. Original live immutable pulls and automatic cleanup are retained in the individual cycle summaries; this assembly did not create a new run, pull, publication or capacity.

The original request/evidence ZIPs, full requests, Buildx provenance, Docker/cloud/serial logs, IPs, credentials, state and tfplans remain private. Published request-reference and buildx-identity files in the standalone cycle directories are curated projections, not replacement original envelopes. The generated set copies only the aggregate verifier's allowlist.

Gate remains false. Nine source components remain unpublished in this set. Redis is external. Issue #3 remains open; bounded two-build concurrency stays a separate mandatory v0.2.0 track. No full workload/runtime acceptance, complete index or release readiness is claimed.
