# Partial nine-component publication set

**9/11, complete=false.** Nine original dispatch bundles; two components missing. The historical directory name remains for link compatibility. No common build run, approved release or full-workload acceptance is assigned.

- Publication-set ID: `trail-supply-1.0.0-set-sha256-1d1e3fab9ac3c33f1bbd7c72b452c7ce65a3f409c3364742c98f7db8cd3c92bf`.
- [publication-index.json](publication-index.json), SHA-256 `8fe3b363ed7398fce2b0c58a028a548a35b393158b90839e9b811c9683b07829`.
- Unchanged schemas: publicationIndexVersion=2, indexKind=publication-set, publicationSetIdentityVersion=1.
- Shared source e6a3be1aedebbca3573e7811bda8ceeb7f986c29, linux/amd64, version 1.0.0.
- Missing: `recommendationservice`, `shippingservice`.

| Component | Producing run / attempt | Tooling and workflow revision | Manifest digest |
|---|---|---|---|
| adservice | [50847413260](https://github.com/DimitryZH/ci-build-platform/actions/runs/50847413260) / 1 | `ce81cd923ae7e46a3bbeab3b94c26e59c67b83ca` | `sha256:d40f8f1ca5c1ff0ad323b83880ab77547a74ec6d65476f2900067c645fc6b694` |
| cartservice | [51155762016](https://github.com/DimitryZH/ci-build-platform/actions/runs/51155762016) / 1 | `843ebab9ff20aad2ca8a85bbc73adda6b2d492f3` | `sha256:8b8fc5def79cdde8e4700effb718fc12ff492b1de6b1889fc3b4f3333def5bc9` |
| checkoutservice | [51185433841](https://github.com/DimitryZH/ci-build-platform/actions/runs/51185433841) / 1 | `c2e6a7739c67d5e639ca2c67f8fd1cace4f6ca2b` | `sha256:13c84726d8b121a348ec0968ccef821609236f90d9b16ccd584a6e41c9cd1bfc` |
| currencyservice | [51363020753](https://github.com/DimitryZH/ci-build-platform/actions/runs/51363020753) / 1 | `d714ce25396829447ce46ca6739741123e763bbd` | `sha256:9fa27399bd04650c6d191755eb2559689e244e6e6190f838ada176c923a2dca5` |
| emailservice | [51436501366](https://github.com/DimitryZH/ci-build-platform/actions/runs/51436501366) / 1 | `d6340e1918ac21226cc9d96c6d665b76266cb42d` | `sha256:74bfc1df44d93814f88092349909488ecdde236c5b12cb05086d807fbd08e58c` |
| frontend | [50694286565](https://github.com/DimitryZH/ci-build-platform/actions/runs/50694286565) / 1 | `5e4d56f80ce7b5d12158460e60ae642b1ab32ca1` | `sha256:217f9928bc9c0adf00d608c523b3f871b58a6219d69996f92c75690e52af0987` |
| loadgenerator | [51499862106](https://github.com/DimitryZH/ci-build-platform/actions/runs/51499862106) / 1 | `95eff7ba0265a412cf7638497c93fb11d1bba0f1` | `sha256:d3d8c78244240eb9f377ae1624e240e6164b93e1586baf3fc1f765fa51b20972` |
| paymentservice | [51611451442](https://github.com/DimitryZH/ci-build-platform/actions/runs/51611451442) / 1 | `ae4ade9e12e164281afe2388c1412b5ceaa54b84` | `sha256:7c8b533a5f406a6e2ab3b7d8c3e3ec076d4f2838734621d0d7e1ffc822a58c25` |
| productcatalogservice | [51627639775](https://github.com/DimitryZH/ci-build-platform/actions/runs/51627639775) / 1 | `7f27115cea4ba3ee8586289b9554a622ab526183` | `sha256:a83115675bfb956c80beb99168ed96534700ea5946e6fc0971ece5abcbc24563` |

Every result retains its own producing source/run/attempt/tooling/workflow/digest. Original dispatch indexes, selected/full plans, release and raw manifest/config bytes remain resolvable under content-addressed bundles. Prior eight components are byte-identical; original productcatalogservice bytes are added. Frontend legacy v1 remains compatible with v2 components metadata. Rebuild from the nine standalone dispatch bundles, never an aggregate as dispatch input. Previous 8/11, 7/11, 6/11, 5/11, 4/11, 3/11 and 2/11 sets remain traceable through [status](status.json) and Git history.

Forward/reverse deterministic rebuilds, all file hashes and eighteen selected request/evidence ZIP digests are verified. Duplicate inputs and require-complete on this partial set are rejected without output. Twelve focused offline tests passed during exact-main preparation; evidence-only edits do not require repeating the full implementation/startup suite. [Registry GET revalidation](registry-revalidation.json) matches raw manifests/configs for all nine images. Original producer JSON bytes are protected from Git text normalization.

[Productcatalogservice run](../51627639775-1/README.md) was the one live dispatch in this cycle. Gate=false, Ready/health 200/traffic 100%, both pins 7f27115, unchanged f23dcac controller digest and canonical Terraform no-op. Automatic runner/VM/disk/IP cleanup was verified; capacity/active runs/locks are absent. PAT and IAM/secrets are unchanged; no controller rebuild/publication or retry/redispatch. Offline assembly performs no additional dispatch/build/push/provisioning. Local probe counters remain distinct from live guest measurements; no future headroom or reproducible rebuild guarantee is claimed. Raw operational/credential/state data stays private; retained metadata is not signed provenance.

Two components, complete workload/runtime acceptance and release readiness remain pending. Issue #3 remains open for all eleven publications; Redis stays external and bounded two-build concurrency remains separate mandatory v0.2.0 work. This is image publication acceptance; full workload/runtime or performance acceptance is not claimed. Earlier Git failure causes remain unknown; deliberate live failure-artifact acceptance is pending.
