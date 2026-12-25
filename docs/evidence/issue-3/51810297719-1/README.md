# Recommendationservice failed publication attempt

[Run 51810297719](https://github.com/DimitryZH/ci-build-platform/actions/runs/51810297719) on `f83fcdceb24b406dd60bcfd8f5e4aaa4a39c0404`, attempt 1, was the only new dispatch.
Hosted source preparation failed at handoff-fetch: exit 128, unclassified.
V3 records stdoutBytes=0, stderrBytes=49, stderrScanTruncated=false and
stderrPrefixes=[fatal]. The label describes formatting only. Raw stderr is not
retained; no authentication/network/ref cause or historical fix is established.

The separate 30-day artifact contains only original-byte failure.json. Normal
payload upload/capacity/build/measure were skipped. No VM/disk/runner/IP was
allocated; automatic deletion is not applicable. Final inventory/runs/locks and
regional IP usage are zero. Registry tag count is zero; no image/result/index
was published, so digest and loaded/pulled verification are not applicable.

Fresh gate-off restored gate=false, Ready/health 200/traffic 100%, both pins
`f83fcdceb24b406dd60bcfd8f5e4aaa4a39c0404`, unchanged controller digest
`sha256:f23dcacdcc114d6e549d25f5d7eee194ce9f9c54cae3a596943624865e21efdf`
and canonical Terraform no-op. IAM/secrets are unchanged. No rerun/redispatch,
manual resource deletion or new controller image. Shippingservice was not run.

Original failure evidence [51631106128](../51631106128-1/README.md) and all
nine-component aggregate bytes remain unchanged: **9/11, complete=false**.
The exact-source local cold benchmark was reused with unchanged producer,
source/plan inputs and runner configuration; its counters are not live guest
measurements. Offline checks: 72 passed, pinned source supplied, no skips.
Raw requests/logs/ZIPs, commands/stderr, credentials, host data and Terraform
state/plans remain private. Review and merge belong to the owner.
