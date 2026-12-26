# GCP Self-Hosted CI Build Platform for GitHub Actions

## Overview

This repository implements a **production-style Continuous Integration (CI) build platform** on Google Cloud Platform (GCP).

The platform provisions **ephemeral self-hosted GitHub Actions runners** on Google Compute Engine (GCE), executes CI workloads, builds Docker images, and publishes them to a container registry.

The project demonstrates practical Platform Engineering and CI concepts, including:

- Infrastructure as Code with Terraform;
- ephemeral, on-demand self-hosted runners;
- GitHub Actions integration;
- GitHub REST API usage for runner registration;
- separation between CI infrastructure and downstream CD/runtime systems;
- explicit documentation and historical validation evidence.

> **Current operating mode:** owner-only execution; the last verified gate is false outside separately authorized cycles. Provisioning is disabled by default. Platform smoke requires a reviewed workload SHA and separate deployment approval; legacy request/build jobs are retained but quarantined.

The accepted frontend [Trail Supply profile](docs/trail-supply-builds.md) adds a
separately pinned manual execution path. It verifies the selected source release,
build inputs and Docker Hub publication identity. Its controller workflow pin is
empty by default. Two frontend publication cycles and automatic cleanup are
verified; the retained frontend+adservice+cartservice+checkoutservice+currencyservice+emailservice+loadgenerator+paymentservice+productcatalogservice+recommendationservice+shippingservice aggregate combines eleven original dispatch bundles: 11/11, complete=true, missingComponents=[]. See the
[sanitized evidence](docs/evidence/issue-3/README.md). The
[all-component selection/aggregation extension](docs/trail-supply-publication.md)
supports reviewed component publications; all eleven image publications are verified. Issue #3 completion is subject to [owner review](docs/issue-3-completion-assessment.md); bounded two-build concurrency remains separate required v0.2.0 work. Complete workload/runtime acceptance and release readiness remain pending.

The retained legacy flow supports sample and explicit AML Online Shop build requests.
See [Online Shop builds](docs/online-shop-builds.md) for request inputs, immutable
handoff, publication metadata and post-merge live validation. Initial Online Shop
live acceptance is pending; [durable evidence](docs/evidence/issue-1/status.json)
distinguishes offline checks from actual publication.

See the [release roadmap](ROADMAP.md) for scope and acceptance gates.

## Architecture

Greenfield deployment uses separate bootstrap, platform and runner Terraform
roots/states. The controller applies only runner state; platform deployment
creates no VM. Provisioning stays disabled until trusted-workflow isolation
is reviewed. See [the deployment guide](docs/deployment_guide.md).

Prepared execution paths are owner-dispatched Platform Smoke and the separately
reviewed Trail Supply frontend profile. They share singleton runner capacity.
Legacy request/build jobs remain quarantined; their implementation is retained.

The common singleton runner is configured as **e2-standard-2: 2 vCPU, 8 GiB RAM**
for all profiles, with the existing 30 GB disk, lifecycle and one-job cleanup.
The [post-merge deployment checklist](docs/shared-runner-8g-deployment.md) requires
a new controller image because it embeds runner Terraform. That rollout and
[cartservice publication acceptance](docs/evidence/issue-3/51155762016-1/README.md)
are verified; gate stays false outside separately authorized cycles.


### Core Components

- **GitHub Actions** — initiates runner provisioning and executes CI workloads.
- **Cloud Run controller** — validates the workflow's `X-Controller-Token` header and invokes Terraform.
- **Terraform** — provisions and manages the GCE runner instance.
- **Google Compute Engine (GCE)** — hosts the ephemeral self-hosted runner.
- **GitHub REST API** — provides the short-lived registration token used by the runner.
- **Docker** — packages the sample application as a container image.
- **Artifact Registry** — stores the controller image, deployed to Cloud Run by verified digest. The retained downstream Docker Hub integration is unchanged.

### High-Level Flow

1. After separate deployment approval, the owner dispatches **Platform Smoke** with an explicitly reviewed workload SHA.
2. The hosted request job validates the dispatch and sends the controller its run ID and selected SHA.
3. The controller checks the shared token, live GitHub owner/settings/run identity, and its configured workload pin.
4. The controller obtains short-lived registration tokens and applies only runner Terraform state.
5. A fresh GCE VM registers as an ephemeral runner for this repository.
6. The smoke job checks out the selected SHA and builds the sample image locally, without publication.
7. After the runner exits, cleanup deletes the VM and its auto-delete disk.

```mermaid
flowchart TD
    A[Owner dispatch with reviewed SHA] --> B[Platform Smoke request]
    B --> C[Cloud Run owner and run checks]
    C --> D[Runner Terraform]
    D --> E[GCE VM with Ephemeral Runner]
    E --> F[GitHub Runner Registration]
    F --> G[Local sample smoke build]
    G --> H[Runner VM and Disk Deletion]
```

### Retained Legacy Flow

The following request/build chain is preserved for a separate integration review.
Its workflow jobs are quarantined and do not currently provision or consume runners.

```mermaid
sequenceDiagram
    participant GH as GitHub
    participant CR as Cloud Run Controller
    participant TF as Terraform
    participant VM as GCE VM / Ephemeral Runner
    participant API as GitHub REST API

    GH->>CR: 1. Send request with X-Controller-Token
    CR->>TF: 2. Invoke runner provisioning
    TF->>VM: 3. Provision and start the GCE VM
    CR->>API: 4. Request short-lived registration and removal tokens
    API-->>CR: 5. Pass expiring tokens through runner Terraform
    VM-->>GH: 6. Register as self-hosted, gce, ephemeral
    GH->>GH: 7. Trigger build workflow on request completion
    GH->>VM: 8. If request succeeded, assign CI job to ephemeral runner
    VM-->>VM: 9. Runner exits and cleanup deletes the VM and disk
```

**Note:** Runner registration and request-workflow completion may overlap in time. The build workflow is triggered after the request workflow completes, and the build job runs only after a matching `self-hosted`, `gce`, `ephemeral` runner becomes available.

## GitHub API Integration

This platform integrates with GitHub Actions and the GitHub REST API to provision ephemeral GCE-based self-hosted runners.

Before runner startup, the controller uses:

`POST /repos/{owner}/{repo}/actions/runners/registration-token`

The short-lived token returned by GitHub is passed to the GitHub Actions runner configuration process so the temporary runner can register with the target repository.

See:

- [`docs/github-integration.md`](docs/github-integration.md) — integration design and security model;
- [`docs/github-integration-validation.md`](docs/github-integration-validation.md) — verified historical workflow-run evidence.

## Architecture Components

### 1. Ephemeral GCE Runner

Runner startup logic lives in [`runner/startup-script.sh`](runner/startup-script.sh).

The current implementation:

- downloads and configures the GitHub Actions runner;
- uses a short-lived registration token obtained by the controller;
- registers the runner with `gce` and `ephemeral` labels;
- configures the runner as ephemeral;
- executes the assigned CI workload;
- deregisters and deletes the VM after the runner process exits.

The GitHub runner registration is ephemeral. Guest cleanup deletes the fresh VM and its boot disk; a cloud-enforced 90-minute DELETE deadline bounds orphan runtime. Live acceptance is still required.

### 2. Cloud Run Controller

The controller application lives under [`cloudrun-controller/`](cloudrun-controller/).

Its role is to:

- expose the HTTP endpoint called by the request workflow;
- validate the shared `X-Controller-Token` header supplied by the workflow;
- invoke Terraform for runner provisioning;
- return a structured HTTP response to the caller.

This validation is performed by the controller application; it is not Cloud Run IAM caller authentication.

### 3. GitHub Actions Workflows

The repository uses two primary workflows:

- [`.github/workflows/request-runner.yml`](.github/workflows/request-runner.yml) — manually requests ephemeral runner capacity through the Cloud Run controller;
- [`.github/workflows/build-and-push.yml`](.github/workflows/build-and-push.yml) — runs the CI workload on `[self-hosted, gce, ephemeral]`.

The build job is conditioned on successful completion of the runner-request workflow.

### 4. Terraform

Terraform definitions under [`terraform/`](terraform/) manage the infrastructure used by the platform.

The repository includes modules for:

- Cloud Run controller infrastructure;
- the private Artifact Registry repository for controller delivery;
- GCE runner infrastructure;
- supporting IAM and shared configuration;
- monitoring-related definitions.

The GitHub integration validation documented in this repository focuses on the runner-request and CI execution flow. Monitoring and alerting are **not used as evidence for the GitHub Developer Program integration claim**.

### 5. Sample Application and Artifact

The sample application is located under [`application/`](application/).

The build workflow:

1. checks out the repository;
2. authenticates to Docker Hub;
3. builds the sample application image;
4. pushes the resulting image to the configured Docker Hub repository.

## Repository Structure

```text
ci-build-platform/
├── .github/
│   └── workflows/
│       ├── request-runner.yml
│       └── build-and-push.yml
├── README.md
├── SUPPORT.md
├── docs/
│   ├── deployment_guide.md
│   ├── github-integration.md
│   ├── github-integration-validation.md
│   ├── troubleshooting.md
│   └── assets/
├── application/
│   ├── Dockerfile
│   └── src/
│       ├── main.py
│       └── requirements.txt
├── cloudrun-controller/
│   ├── Dockerfile
│   └── app/
│       ├── app.py
│       └── requirements.txt
├── runner/
│   └── startup-script.sh
└── terraform/
    ├── backend.tf
    ├── providers.tf
    ├── variables.tf
    ├── cloud-run-controller/
    ├── bootstrap/
    ├── runner/
    └── monitoring/
```

Key documentation:

- [`README.md`](README.md)
- [`docs/github-integration.md`](docs/github-integration.md)
- [`docs/github-integration-validation.md`](docs/github-integration-validation.md)
- [`docs/deployment_guide.md`](docs/deployment_guide.md)
- [`docs/troubleshooting.md`](docs/troubleshooting.md)
- [`SUPPORT.md`](SUPPORT.md)

## Deployment Model

### Prerequisites

To deploy the platform, you need:

- a GCP project with billing enabled;
- permission to create the required Cloud Run, GCE, IAM, and related resources;
- Terraform;
- a GitHub repository with Actions enabled;
- the required GitHub and controller credentials;
- a container registry account.

### High-Level Setup

1. Configure the Terraform backend, providers, and variables.
2. Provision bootstrap infrastructure and, after separate approval, the controller's Artifact Registry repository.
3. Publish the reviewed controller image to Artifact Registry, verify its digest, then plan and obtain approval for platform deployment. This creates no runner VM.
4. Configure the required GitHub Actions secrets.
5. Keep the execution gate false until settings, credentials, workflow/image provenance and the workload pin are reviewed.
6. After separate deployment and acceptance approval, manually run **Platform Smoke**.
7. Verify the local sample build, runner removal and VM/disk cleanup, then repeat with fresh capacity.

For detailed deployment instructions, see [`docs/deployment_guide.md`](docs/deployment_guide.md).

## Retained Legacy Workflow Properties (Quarantined)

### Request Ephemeral Runner

The request workflow:

- is triggered manually with `workflow_dispatch`;
- calls the Cloud Run controller with the shared `X-Controller-Token` header;
- requests provisioning of the temporary GCE runner.

Automatic push-based provisioning is intentionally disabled because the demo GCP infrastructure is not kept running continuously.

### Build and Push Docker Image

The build workflow:

- is triggered by completion of **Request Ephemeral Runner**;
- executes the build job only when the preceding request workflow completed successfully;
- targets `[self-hosted, gce, ephemeral]`;
- checks out the source;
- builds the Docker image;
- pushes the image to Docker Hub.

### Cleanup

The runner is configured as ephemeral. Normal cleanup deletes the VM and auto-delete disk; stopped leftovers require operator reconciliation.

## Validation

Historical successful GitHub Actions runs demonstrate that the runner-request and CI build workflows have completed successfully as a linked flow.

The verified runs are documented in:

[`docs/github-integration-validation.md`](docs/github-integration-validation.md)

That document intentionally distinguishes between:

- evidence directly visible in GitHub Actions metadata;
- behavior established by the repository implementation;
- behavior that cannot be independently inferred from workflow status alone.

## Security Model

The repository demonstrates several security-oriented design choices:

- short-lived GitHub runner registration tokens;
- ephemeral self-hosted runners;
- controller and runner responsibilities separated across different service accounts;
- sensitive credentials kept outside committed source code;
- application-level validation of the shared `X-Controller-Token` header by the Cloud Run controller;
- temporary runner lifecycle rather than a permanently shared build host.

Exact IAM configuration and credential setup are documented in [`docs/deployment_guide.md`](docs/deployment_guide.md).

## Project Scope and Boundaries

This project implements a **CI build platform**.

### In Scope

- GitHub Actions integration;
- GitHub REST API runner registration;
- ephemeral self-hosted runners on GCE;
- Cloud Run controller;
- Terraform-based provisioning;
- CI workload execution;
- Docker image creation;
- container image publishing.

### Out of Scope

- long-running application runtime infrastructure;
- production or staging application deployment;
- release orchestration;
- Continuous Delivery (CD);
- application-level SRE operations.

### Delivery Boundary

```text
Manual Runner Request
        ↓
GitHub Actions
        ↓
Ephemeral Self-Hosted Runner on GCE
        ↓
Build
        ↓
Container Image Published
        ↓
END OF CI PLATFORM RESPONSIBILITY
```

Downstream deployment and runtime operations are intentionally handled outside this repository.

## Why a Custom Runner Platform?

Google and the broader Terraform ecosystem provide reusable approaches for running GitHub Actions runners at scale.

This project intentionally takes a smaller, transparent approach:

- direct GCE-based ephemeral runners;
- no GKE dependency for the runner control plane;
- explicit Cloud Run controller;
- inspectable Terraform and bootstrap logic;
- clear visibility into the runner registration and lifecycle path.

The goal is not to replace large-scale managed runner solutions, but to demonstrate the architecture and operational mechanics of a self-hosted ephemeral runner platform.

## Use Cases

The architecture is relevant to scenarios that need:

- isolated self-hosted CI execution;
- custom build environments;
- temporary compute instead of permanently running build hosts;
- explicit control over the runner lifecycle;
- GCP-hosted CI infrastructure integrated with GitHub Actions.

## Project Status

This is a working engineering project with an implemented GitHub REST API integration and documented historical validation.

Owner-only execution is prepared behind a disabled-by-default gate. Historical
validation of the legacy chain is not acceptance of this new deployment; final
image, credentials, IAM access and live cleanup still require approved validation.

## License

This project is licensed under the **MIT License**.

## Support

For support information, see [`SUPPORT.md`](SUPPORT.md).
