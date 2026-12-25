# Partial ten-component publication set

**10/11, complete=false.** Ten original dispatch bundles; only shippingservice is missing. The historical directory name remains for link compatibility. No common build run, approved release or full-workload acceptance is assigned.

- Publication-set ID: `trail-supply-1.0.0-set-sha256-7ff58785f903d84863ba5b667c03e16f46d595d3482937b1c3adafecdcf91846`.
- [publication-index.json](publication-index.json), SHA-256 `62f443bb3369996ee7dd62d8c4d3b56f0b64e76ec1bdd4e88a432c4e34df0ead`.
- Shared source e6a3be1aedebbca3573e7811bda8ceeb7f986c29, linux/amd64, version 1.0.0.
- Schemas unchanged: publicationIndexVersion=2, indexKind=publication-set, publicationSetIdentityVersion=1.
- Missing: `shippingservice`.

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
| recommendationservice | [51821903445](https://github.com/DimitryZH/ci-build-platform/actions/runs/51821903445) / 1 | `6a1eabd576978f0a4f8fab6e49e47ec5f043b36b` | `sha256:dd19c657a22aaa30e2cb1dbacf7975980520fcc9b168400e7b433d788c71946d` |

Every result preserves its own source/run/attempt/tooling/workflow/digest. Original results, dispatch indexes, selected/full plans, release and raw manifest/config bytes remain resolvable under content-addressed bundles. Prior nine components are unchanged; original recommendationservice bytes are added. Legacy frontend v1 remains compatible with v2 component metadata. Rebuild from ten standalone dispatch bundles; never supply an aggregate as a dispatch input. Previous 9/11 and earlier sets remain traceable through [status](status.json) and Git history.

Forward/reverse deterministic rebuilds, all retained associations/hashes and twenty selected request/evidence ZIP digests are checked. Duplicate inputs and require-complete reject this partial set without output. [Registry observations](registry-revalidation.json) retain their individual timestamps: prior nine observations are unchanged; recommendationservice was independently verified in this cycle. JSON bytes are protected from Git normalization.

Recommendationservice [run 51821903445](../51821903445-1/README.md) passed exactly one owner-authorized publication acceptance on 6a1eabd: build/push, source/plan/run references, raw manifest/config hashes and loaded/runner-pulled/operator-pulled identity verified. Automatic runner/VM/disk/IP cleanup was confirmed under the runner identity, with no remaining capacity/active runs/locks. Fresh gate-off restored gate=false, Ready/health 200/traffic 100%, both pins 6a1eabd, unchanged f23dcac controller digest and canonical no-op. Existing repository/PAT and exact-source c35a729 local benchmark were reused; no resources/guards/source policy or IAM/secrets changed. No controller rebuild/publication, Smoke, rerun/retry/redispatch or shippingservice dispatch occurred. The ten original dispatch bundles now aggregate to **10/11, complete=false**, preserving separate source/run/attempt/tooling/workflow/digest references. Shippingservice remains pending. Historical failures 51631106128 and 51810297719 remain unchanged; success does not establish or fix their cause, and the v4 failure-artifact branch was not exercised. Issue #3 stays open; bounded two-build concurrency remains separate mandatory v0.2.0 work. Full workload/runtime acceptance and release readiness are not claimed.
