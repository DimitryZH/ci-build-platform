# Greenfield deployment and approval gates

The architecture remains GitHub Actions → Cloud Run controller → Terraform →
one on-demand GCE runner. Deployment uses **new state**, never the state or
credentials of another environment. Project-specific files and reports belong
in private operational storage, not this public repository.

## State and identity boundaries

| Root | State | Managed resources | Operator |
|---|---|---|---|
| `terraform/bootstrap` | Fresh local bootstrap state, backed up privately | Bucket, SA, custom IAM, VPC/subnet, empty secrets | Human bootstrap operator |
| `terraform` | GCS `platform/<environment>` | Artifact Registry, Cloud Run, invoker binding, monitoring | Human deployment operator |
| `terraform/runner` | GCS `runner/<environment>` | One named VM and auto-delete boot disk | Controller SA |

Only the runner root and startup script are copied into the controller image.
Controller IAM has no Cloud Run management, IAM management, or platform-state
object access. It can list bucket object names for backend discovery; object
reads/writes are conditioned on the runner prefix. The runner SA has only
permission to delete the configured runner VM. No service account keys exist.

The controller's compute custom role is project-scoped for create/read/delete
and dependent disk/network operations. This is narrower than Compute Admin,
but does not enforce a machine-size spending cap. Use a dedicated project,
review role permissions, and verify effective access after bootstrap.

## Authentication and preflight

Use a private directory for `CLOUDSDK_CONFIG`, a named configuration, and a fresh
ADC login within that directory. Set the target project and billing/quota project
explicitly. Verify the reported config directory **before** either login. On
PowerShell environment variables use `$env:NAME`, with underscores preserved.
Do not copy or overwrite the ADC of other environments.

Verify the active operator, project identity, enabled billing, IAM, resource
inventory, regional quotas and effective organization policies. API activation
must be separately authorized. Enabling Compute/Run can enable dependencies and
create default networks/service agents; record these without deleting them.

## Bootstrap preparation — no apply yet

1. Use a clean working directory without old `.terraform`, state, tfvars or
   credentials. The legacy ignored root `terraform.tfvars` must not be loaded.
   Never run state migration or import from the old environment.
2. Create a private bootstrap var file containing `project_id`, `state_bucket`,
   `region`, `zone`, `environment`, and an approved subnet CIDR. Copy a reviewed
   nonsensitive example below; no real secret values are required.
3. Initialize `terraform/bootstrap`, validate, and save a plan with that var file.
   Review resources, custom IAM permissions and conditions, prevent_destroy,
   bucket versioning/soft-delete lifecycle, location and cost.
4. **Stop for explicit bootstrap plan approval.** That approval does not approve
   platform deployment or runner provisioning.

```hcl
project_id   = "YOUR_NEW_PROJECT"
state_bucket = "YOUR_GLOBALLY_UNIQUE_STATE_BUCKET"
region       = "us-central1"
zone         = "us-central1-a"
environment  = "dev"
subnet_cidr  = "10.70.0.0/24"
```

The bootstrap root never manages secret payload versions. The network has no
inbound allow rules. External ephemeral IPv4 provides outbound connectivity;
no Cloud NAT, load balancer, Scheduler or paid orchestration service is added.
Do not route this subnet into privileged networks without a separate review.

## After bootstrap approval

Apply only the approved saved bootstrap plan with the approved credentials.
Back up its local state privately. If subsequently configuring a backend for
this **new** bootstrap state, give it its own prefix and review that operation;
never migrate any previous environment's state.

A newly created custom role may not yet be visible to Cloud Storage when its
bucket binding is written. If that apply fails, preserve the partial state and
verify bucket/role project ownership before treating propagation as the cause.
Prepare a fresh plan of remaining actions and obtain any approval required for
that changed plan; do not replay a stale plan, broaden IAM, or destroy successful
resources to work around the error. A successful retry alone is not root-cause proof.

Verify IAM with the new identities, including negative tests: controller cannot
read/write platform state, change IAM or update Cloud Run; runner cannot read
secrets/state. Confirm that the self-delete condition matches the intended VM
resource name. Exact API permission compatibility still requires live acceptance.

Rotate the compromised PAT/shared token with the owner. Do not revoke credentials
used elsewhere without authorization. The new fine-grained PAT must be scoped to
this repository and the required runner Administration API permissions. Add new
secret versions directly through an approved private channel; never through
Terraform variables, tfvars, shell arguments, build args, source, or chat.
Cloud Run reads Secret Manager references at startup; redeploy a revision after
rotation so runtime environment values refresh. Pin specific versions when
operational version IDs are available.

## Platform preparation — separate approval

The [Trail Supply frontend profile](trail-supply-builds.md) has a separate
`approved_trail_workflow_sha` input, empty by default. Keep
`trusted_workflows_approved=false` while reviewing or deploying its controller
image/configuration. The exact profile JSON ships inside that image; reviewing
a workflow alone does not update deployed source/plan/destination policy.
Preserve the independent Platform Smoke workflow/workload pins. New publication
and live acceptance require their own authorization after deployment readiness.

Build the controller locally from the reviewed checkout using its allowlisted
Dockerfile and `.dockerignore`. Keep all provider lockfiles in Git and maintain
Linux/Windows checksums with `terraform providers lock`. Run the local image
and shell tests before requesting permission to publish. Publish only after
authorization and use the resulting registry digest for `controller_image`.
A local image ID is not a published registry digest.

Runner Terraform is copied into the controller image, including main.tf. The
shared singleton now specifies e2-standard-2 (2 vCPU/8 GiB) for every profile;
this is not an env/tfvars override of the old image. Follow the
[8 GiB rollout checklist](shared-runner-8g-deployment.md): rebuild from exact merged
main, publish once under separate authorization, verify the actual registry digest,
and only then save the full platform image+both-pins plan with gate=false. No
controller/runner IAM or secrets changes are required by the size change.

### Controller delivery through Artifact Registry

The canonical platform root owns the private regional Docker repository
`ci-platform` at **`google_artifact_registry_repository.controller_images`**.
Its project and location come from the existing `project_id` and `region` inputs.
Immutable tags and `prevent_destroy` protect reviewed images and the repository.
The resource is not part of bootstrap or runner state. Keep this exact address
when an existing platform state already manages the repository: no import,
recreation or state migration is needed, and its plan must be no-op.

Enable the Artifact Registry API only with approval. The deployment operator
needs repository creation and image upload/download permissions. The Cloud Run
service agent needs image download access; the existing service-agent role
normally provides this within the same project. Verify the actual IAM policy
before adding grants. Do not grant registry write access to controller or runner
identities. Do not enable paid scanning as a side effect of controller delivery.

Delivery has three separately reviewed stages:

1. If the repository does not exist, prepare a repository-only plan from
   `terraform/`, using the private platform/image inputs and the platform backend.
   A targeted plan for `google_artifact_registry_repository.controller_images`
   is only a prerequisite step: inspect it and obtain approval before apply.
   For an already-managed repository, skip creation and require no-op.
2. After publication approval, push the reviewed **linux/amd64** controller image
   to the repository. For an already-built verified image, tag its existing
   image ID and push it without rebuilding. Use a commit-specific tag, never
   overwrite a reviewed tag, and keep the existing controller image unchanged
   until the replacement is verified.
3. Verify the destination manifest digest and image content, then set the private
   `controller_image` input to the Artifact Registry reference **by digest**.
   Prepare a full platform plan and obtain deployment approval. A repository
   apply changes state, so regenerate any earlier full plan after publication.

The following Bash examples assume the isolated GCP configuration from preflight
and privately supplied `PROJECT_ID`, `REGION`, `REVIEWED_COMMIT_SHA` and
`VERIFIED_IMAGE_ID`. Set `PUBLISHER_DOCKER_CONFIG` to a new private Docker auth
directory without a cached
credential helper; log in to `${REGION}-docker.pkg.dev` as `oauth2accesstoken`
with a short-lived token from the isolated ADC through `--password-stdin`.
Never put that token in command arguments or source. Select the local Docker
engine explicitly if a custom context is unavailable in the new auth directory.
Remove its auth file after publication; do not modify global Docker credentials.

```bash
CONTROLLER_REPO="${REGION}-docker.pkg.dev/${PROJECT_ID}/ci-platform/ci-runner-controller"
CONTROLLER_TAG="${CONTROLLER_REPO}:git-${REVIEWED_COMMIT_SHA}"
docker image tag "$VERIFIED_IMAGE_ID" "$CONTROLLER_TAG"
docker --config "$PUBLISHER_DOCKER_CONFIG" push "$CONTROLLER_TAG"
```

Read the destination digest from the registry and verify its manifest by that
digest. Confirm the config digest/image ID, architecture, revision label and
uncompressed RootFS match the reviewed image. A transfer can use a different
compressed layer representation, so the source registry's manifest digest is
not proof of the destination digest. Stop on unexpected content differences.
Set `VERIFIED_DESTINATION_DIGEST` to the complete `sha256:...` destination digest.

```bash
docker --config "$PUBLISHER_DOCKER_CONFIG" manifest inspect \
  "${CONTROLLER_REPO}@${VERIFIED_DESTINATION_DIGEST}"
```

Store the resulting reference only in private environment inputs:

```hcl
controller_image = "REGION-docker.pkg.dev/PROJECT_ID/ci-platform/ci-runner-controller@sha256:64_HEX_DIGEST"
trusted_workflows_approved = false
```

Both the initial repository plan and every subsequent platform plan must use
the canonical `terraform/` root, the existing approved backend and explicit
private var files. Do not leave legacy `terraform.tfvars` or auto-loaded inputs
in that root. After adopting an existing repository, require an authenticated
no-op plan before changing delivery or deployment. Keep backend metadata, saved
plans, credentials, environment values and operational reports outside Git.

This delivery path applies only to the controller. Downstream build destinations
and the retained Docker Hub integration are unchanged. Platform smoke still
builds its sample locally without publication.

Use bootstrap outputs for the SA emails, subnet, bucket and secret resource IDs.
No PAT or shared token is accepted by the platform or bootstrap Terraform roots.
Configure a fresh partial GCS backend with `bucket` and `prefix=platform/dev`.
The controller receives the same bucket and `prefix=runner/dev` at runtime.
All init operations must use the new bucket and an explicit prefix; never
reuse cached backend metadata or pass `-migrate-state` from the old environment.
GCS backend init can create an empty default state object. That is backend
initialization, not a platform or runner deployment. Verify that a fresh state
contains no managed resources before proceeding. An operator init is not an
access test of the controller identity; verify those separately.

Set `trusted_workflows_approved=false` until the combined owner-only controls
are verified. Keep one public personal repository, restrict PR creation to
collaborators, require approval for all external contributors, and confirm that
only the owner has access and no old untrusted PR/run is pending. The controller
rechecks these settings and verifies the owner-dispatched smoke run independently.
Pin `approved_workflow_sha` to the reviewed workflow commit on main and
`approved_workload_sha` to the reviewed workload commit; the manual workload
input must match it. Any main update requires reviewing the new workflow pin
before capacity can be requested. Keep legacy request/build jobs quarantined. Workflow `if`
checks, labels and approval UI alone are not the boundary. See
[GitHub integration](github-integration.md) for the controller checks. Remote main
and the final image must actually contain the reviewed code before the gate is
opened; local tests alone do not establish that fact.

Save a final authenticated platform plan using real bootstrap outputs, secret
references, and published image digest. Review the public allUsers invoker and
shared-token model explicitly. **Stop for platform deployment approval.** The
platform plan contains no VM. Configure GitHub secrets only after authorization:
new `CLOUD_RUN_CONTROLLER_URL`, new `CLOUD_RUN_TOKEN`; verify Docker Hub secrets
separately. Root `controller_url` exposes the new endpoint.

## Runtime lifecycle and recovery

Each `/run` validates a nonempty shared token with constant-time comparison,
checks the trusted-workflow gate, and obtains a generation-guarded GCS lease.
It rejects an existing active VM or active matching GitHub registration. Offline
stale registrations are removed before obtaining fresh short-lived registration
and removal tokens. These tokens expire, but can exist in runner state and VM
startup metadata; **the long-lived PAT never leaves the controller process**.

Terraform init is explicitly configured for runner state. Apply uses locking,
a 30-second lock wait and forced replacement of a stopped previous VM. No
create-before-destroy or stopped-disk reuse occurs. Controller subprocesses have
a shared 780-second budget covering GitHub checks, registration APIs and Terraform,
with a separate bounded lease-cleanup allowance and process-group termination; provider output is
suppressed so errors do not disclose startup credentials. Cloud Run concurrency
and maximum instances are 1; the GCS lease also covers overlapping revisions.

The guest verifies the pinned runner SHA-256, creates its own user, registers
ephemerally with auto-update disabled, runs one job with a 70-minute limit, then
attempts deregistration and VM deletion even on setup/job failure. GCE STANDARD
scheduling sets a 90-minute maximum runtime with DELETE as the independent
orphan backstop. Standard E2 uses `MIGRATE` for host maintenance; this does not
replace the runtime DELETE deadline. The boot disk is auto-deleted. An ephemeral
GitHub registration and a fresh GCE VM are separate properties; neither is
established by labels alone.

Do not automatically retry ambiguous provisioning failures: first inspect VM,
operation, registration and runner state. A crashed controller can leave a
request lease or Terraform lock. Confirm no process/operation is active and
record the lock generation before an operator removes a stale lock. Never
automatically steal a lease or force-unlock an active apply. If create completed
without a state write, reconcile only this new runner resource before retry.

The GCE DELETE deadline applies to running instances. A manual guest shutdown
can leave a stopped VM/disk: inspect and remove it through a reviewed runner
plan. Guest cleanup deliberately does not shut down if delete fails, so it does
not clear the running deadline. Failure of GitHub deregistration can leave an
offline entry, which the next authorized request reconciles.

## Platform-only validation

Run unit tests using `tests/test_controller.py` and `tests/test_owner_execution.py`.
Run `test_runner_startup.py` in
the locally built Linux image with networking disabled. The command fakes
exercise startup success, setup/checksum failure, job failure and timeout.
Validate all three Terraform roots independently and run actionlint on
all three workflow files. Legacy job conditions are intentionally false while
their implementation is retained for a separate review; actionlint suppresses
only that exact warning on those two legacy paths. Unit tests and the fake-backed
startup tests do not provision runners, invoke applications or publish artifacts.

After platform deployment approval and isolation verification, manually dispatch
**Platform Smoke** on reviewed main: one runner, tool checks, local sample Docker
build, no registry publication and no downstream application integration. Verify
registration, job assignment, VM/disk deletion and a second fresh-VM cycle.
Confirm rejected authentication and concurrent capacity behavior. Verify the
cloud-enforced deadline in live configuration, not by waiting for a costly orphan.

Controller logs are available in Cloud Logging. Guest startup/runner output is
serial output unless an approved guest logging agent is added. Existing runner
log metrics do not imply log shipping. Configure notification channels before
claiming delivered alerts. Retain acceptance evidence privately.
