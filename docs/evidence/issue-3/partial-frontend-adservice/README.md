# Partial frontend + adservice + cartservice publication set

**3/11, complete=false.** Offline assembly of three original dispatch bundles, not a new build run, release or full-workload acceptance. The historical directory name is retained for link compatibility.

- Publication-set identity: `trail-supply-1.0.0-set-sha256-1d4fa869cbcb40e95c337557e4b1f9e45a2b2985c50d87fea163ccbb60fb2595`.
- [publication-index.json](publication-index.json), SHA-256 `b9d5ff876579c17c5e1e1891cf2ac90b805974bb245a45638714edd7771185cc`.
- Unchanged producer schema: publicationIndexVersion=2, indexKind=publication-set, publicationSetIdentityVersion=1.
- Shared source `e6a3be1aedebbca3573e7811bda8ceeb7f986c29`, linux/amd64, source version 1.0.0.
- Eight missing components: `checkoutservice`, `currencyservice`, `emailservice`, `loadgenerator`, `paymentservice`, `productcatalogservice`, `recommendationservice`, `shippingservice`.

| Component | Producing run / attempt | Tooling and workflow revision | Manifest digest |
|---|---|---|---|
| adservice | [50847413260](https://github.com/DimitryZH/ci-build-platform/actions/runs/50847413260) / 1 | `ce81cd923ae7e46a3bbeab3b94c26e59c67b83ca` | `sha256:d40f8f1ca5c1ff0ad323b83880ab77547a74ec6d65476f2900067c645fc6b694` |
| cartservice | [51155762016](https://github.com/DimitryZH/ci-build-platform/actions/runs/51155762016) / 1 | `843ebab9ff20aad2ca8a85bbc73adda6b2d492f3` | `sha256:8b8fc5def79cdde8e4700effb718fc12ff492b1de6b1889fc3b4f3333def5bc9` |
| frontend | [50694286565](https://github.com/DimitryZH/ci-build-platform/actions/runs/50694286565) / 1 | `5e4d56f80ce7b5d12158460e60ae642b1ab32ca1` | `sha256:217f9928bc9c0adf00d608c523b3f871b58a6219d69996f92c75690e52af0987` |

## Retained associations and compatibility

Results and selected/full plans remain original bytes under `bundles/<original-index-sha256>/`; original dispatch indexes, release records and raw export/registry manifest/config are retained by the existing verifier allowlist. Frontend v1 and components v2 dispatch bundles remain compatible. No original result/index was rewritten, and no common build run is invented. Re-aggregate from the three standalone cycle directories, never an aggregate as a dispatch input. The legacy frontend registry-manifest.json remains independently retained/verified.

Adding cartservice changes result membership and therefore the content-addressed set ID. [status.json](status.json) records producing references, relative-file hashes and the previous 2/11 set's Git revision/index hash. Set identity is not signed provenance or an approved release ID. The original two-component snapshots remain available in Git history and their original content-addressed bundle bytes remain unchanged here.

## Validation and boundaries

Deterministic rebuild in all six input orders and every relative SHA-256 association are checked. Missing/duplicate/incompatible results are rejected by the existing verifier; --require-complete must reject this partial set without output. Six selected request/evidence ZIP hashes match recorded GitHub digests. Twelve focused component/aggregation offline tests pass. New standalone JSON snapshots disable Git text normalization; copied aggregate raw bytes preserve the existing policy. Full implementation/startup/Terraform checks were not rerun for this evidence-only change.

[Fresh read-only registry revalidation](registry-revalidation.json) checks all three tag/digest manifests and raw config bytes against retained originals, without pull/build/push. The [cartservice cycle](../51155762016-1/README.md) records its earlier successful live memory guard/build/push/identity and automatic cleanup; this assembly does not perform that cycle again.

Raw requests, Buildx provenance, ZIPs/logs, host/IP/resource URLs, credentials, state and plans remain private. Request-reference/buildx-identity are curated projections, not replacement producer envelopes. The safe cartservice memory-v2 JSON is retained separately in its cycle directory; it is not a new producer schema or an input list.

Gate=false. Issue #3 remains open for all eleven source publications; Redis is external. Bounded two-build concurrency stays a separate mandatory v0.2.0 track. No complete workload/runtime acceptance, complete index or release readiness is claimed.
