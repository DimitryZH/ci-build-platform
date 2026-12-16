# GitHub integration and trust boundary

GitHub Actions requests a runner through a Cloud Run controller, authenticated
by `X-Controller-Token`. Cloud Run is publicly invokable under the existing
application authentication model, subject to owner review. Missing, empty and
incorrect secrets are rejected before cloud access or Terraform execution.

The controller alone can read the repository-scoped PAT from Secret Manager.
It calls the repository runner API to obtain short-lived registration/removal
tokens and reconcile offline registrations. Only those expiring tokens reach
runner Terraform state and startup metadata. The runner SA has no Secret Manager
or Terraform state access. The ephemeral runner runs one job; guest cleanup and
the GCE runtime deadline delete its fresh VM and auto-delete disk.

Provisioning is disabled by default through `trusted_workflows_approved=false`.
The selected model retains one public personal repository with only its owner
as collaborator: PR creation is restricted to collaborators, and all external
fork workflows require approval. Existing PRs, pending runs and all workflow
entry points must also be audited; these settings are not retroactive cleanup.
Unexpected collaborators or invitations are blockers, never silently removed.

The only locally permitted runner entry point is owner-dispatched Platform Smoke
on main. The controller independently checks live GitHub settings, collaborators,
run actor/triggering actor, event, attempt, workflow path and current main revision
before touching runner capacity. A workload SHA selected and acknowledged by the
owner must exactly match `approved_workload_sha` in the reviewed deployment
configuration. This pin is empty by default and cannot be opened accidentally.
The workflow revision must also equal the separately configured
`approved_workflow_sha`; advancing main does not implicitly approve new workflow
code. Both pins must be selected in the reviewed platform configuration.
Run receipts prevent replay. The PAT additionally needs Actions read access for
run verification; API failures fail closed. Labels/if conditions are not the
authorization boundary, and a reviewed SHA is not inferred from a branch name.

Legacy request/build jobs are intentionally quarantined locally with false job
conditions, preserving their implementation for a separate integration review.
They cannot consume smoke capacity after these changes are deployed. No legacy
artifact chain is consumed by platform smoke. Local changes are not proof of
the live main/image configuration; deployment and runtime verification remain
separate approval gates.

`platform-smoke.yml` provides an independent manual platform acceptance path.
It checks out the owner's explicitly selected pinned workload revision, builds
only the repository's sample image locally, without publishing or
calling downstream integrations. No workflow dispatch or GitHub secret update
is part of the preparation stage.

Required Actions secrets remain `CLOUD_RUN_CONTROLLER_URL`, `CLOUD_RUN_TOKEN`,
`DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`. Replace the first two for a new
environment and verify registry credentials separately. Never reuse credentials
known to be exposed, and never revoke shared credentials without owner review.

See [deployment guide](deployment_guide.md) for state boundaries, approvals,
credentials, recovery and acceptance. Historical runs in
[validation evidence](github-integration-validation.md) validate an earlier
environment and do not establish acceptance of a new deployment.
