# Partial frontend + adservice + cartservice + checkoutservice + currencyservice publication set

**5/11, complete=false.** Five original dispatch bundles, with six components missing. The historical directory name is retained for link compatibility. This is not a common build run, approved release or full-workload acceptance.

- Publication-set ID: `trail-supply-1.0.0-set-sha256-f644c52f2efc56e73d990a8135f2707b193e2e10d77d1ebc2c586499c48b05b7`.
- [publication-index.json](publication-index.json), SHA-256 `41494ff95c5222f2abff1a8c0bb60247fd56df1fedf4c7ac6229a96d68df8dbb`.
- Unchanged schemas: publicationIndexVersion=2, indexKind=publication-set, publicationSetIdentityVersion=1.
- Shared source `e6a3be1aedebbca3573e7811bda8ceeb7f986c29`, linux/amd64, version 1.0.0.
- Missing: `emailservice`, `loadgenerator`, `paymentservice`, `productcatalogservice`, `recommendationservice`, `shippingservice`.

| Component | Producing run / attempt | Tooling and workflow revision | Manifest digest |
|---|---|---|---|
| adservice | [50847413260](https://github.com/DimitryZH/ci-build-platform/actions/runs/50847413260) / 1 | `ce81cd923ae7e46a3bbeab3b94c26e59c67b83ca` | `sha256:d40f8f1ca5c1ff0ad323b83880ab77547a74ec6d65476f2900067c645fc6b694` |
| cartservice | [51155762016](https://github.com/DimitryZH/ci-build-platform/actions/runs/51155762016) / 1 | `843ebab9ff20aad2ca8a85bbc73adda6b2d492f3` | `sha256:8b8fc5def79cdde8e4700effb718fc12ff492b1de6b1889fc3b4f3333def5bc9` |
| checkoutservice | [51185433841](https://github.com/DimitryZH/ci-build-platform/actions/runs/51185433841) / 1 | `c2e6a7739c67d5e639ca2c67f8fd1cace4f6ca2b` | `sha256:13c84726d8b121a348ec0968ccef821609236f90d9b16ccd584a6e41c9cd1bfc` |
| currencyservice | [51363020753](https://github.com/DimitryZH/ci-build-platform/actions/runs/51363020753) / 1 | `d714ce25396829447ce46ca6739741123e763bbd` | `sha256:9fa27399bd04650c6d191755eb2559689e244e6e6190f838ada176c923a2dca5` |
| frontend | [50694286565](https://github.com/DimitryZH/ci-build-platform/actions/runs/50694286565) / 1 | `5e4d56f80ce7b5d12158460e60ae642b1ab32ca1` | `sha256:217f9928bc9c0adf00d608c523b3f871b58a6219d69996f92c75690e52af0987` |

## Original bytes and associations

Results retain their own producing run/attempt/tooling/workflow revision. Selected/full plans, release records, original dispatch indexes and raw image manifests/configs resolve under content-addressed `bundles/<original-index-sha256>/`. Original frontend/adservice/cartservice/checkoutservice files are unchanged; the existing verifier adds currencyservice original bytes. Frontend v1 remains compatible with components v2 dispatch bundles. The separately retained legacy frontend registry manifest is verified without rewriting its original result.

Rebuild using the five original standalone dispatch bundles, never an aggregate as a dispatch input. Adding currencyservice changes membership and the content-addressed set ID. [status.json](status.json) retains the preceding 4/11 set's revision/hash plus earlier 3/11 and 2/11 history. Old cycle summaries describe their original acceptance observations; this aggregate is the current coverage reference. No common build identity or signed provenance is invented.

## Verification and limits

Forward/reverse deterministic rebuilds, original bytes and all relative hashes are checked; duplicate inputs and --require-complete on this partial set are rejected without output. Ten selected request/evidence ZIP hashes match recorded GitHub digests. Twelve focused offline component/aggregation tests pass. Full implementation/startup tests are not rerun for evidence-only tracked changes. JSON raw bytes remain protected from Git text normalization.

[Read-only registry revalidation](registry-revalidation.json) compares tag/digest manifests and raw configs for all five images. Currencyservice [run 51363020753](../51363020753-1/README.md) was the one owner-authorized live acceptance in this pass. After successful publication/identity/automatic cleanup, fresh gate-off restored false and canonical no-op; assembly performs no additional dispatch/build/push/provisioning.

New public projections omit raw requests, full Buildx provenance, ZIPs/logs, credentials, IP/host/resource URL dumps, state and Terraform plans. Reused local currencyservice benchmark counters are explicitly distinct from live guest measurements and do not create a new runtime memory guard. A successful publication does not guarantee future headroom or byte-identical rebuilds.

Gate=false. Issue #3 remains open for frontend followed by all eleven publications; Redis stays external. Bounded two-build concurrency remains separate mandatory v0.2.0 work. Six components, complete workload/runtime acceptance and release readiness remain pending.
