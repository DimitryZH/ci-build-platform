locals {
  runner_name   = "ci-runner-${var.environment}"
  runner_prefix = "runner/${var.environment}"
}

# Authenticated precreation plans verify the project identity without mutations.
data "google_project" "target" {
  project_id = var.project_id
}

resource "google_storage_bucket" "state" {
  project                     = var.project_id
  name                        = var.state_bucket
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false
  versioning { enabled = true }
  soft_delete_policy { retention_duration_seconds = 604800 }
  lifecycle_rule {
    condition {
      days_since_noncurrent_time = 30
      with_state                 = "ARCHIVED"
    }
    action { type = "Delete" }
  }
  lifecycle { prevent_destroy = true }
}

resource "google_service_account" "controller" {
  project      = var.project_id
  account_id   = "ci-controller-sa"
  display_name = "CI runner provisioner"
}
resource "google_service_account" "runner" {
  project      = var.project_id
  account_id   = "ci-runner-sa"
  display_name = "CI runner self-cleanup only"
}

resource "google_compute_network" "runner" {
  project                 = var.project_id
  name                    = "ci-runner-${var.environment}"
  auto_create_subnetworks = false
}
resource "google_compute_subnetwork" "runner" {
  project                  = var.project_id
  name                     = "ci-runner-${var.environment}"
  region                   = var.region
  network                  = google_compute_network.runner.id
  ip_cidr_range            = var.subnet_cidr
  private_ip_google_access = true
}
# No ingress rules: implied deny ingress, implied allow egress. No NAT/LB.

resource "google_secret_manager_secret" "controller_token" {
  project   = var.project_id
  secret_id = "ci-controller-token"
  replication {
    auto {}
  }
  lifecycle { prevent_destroy = true }
}
resource "google_secret_manager_secret" "github_pat" {
  project   = var.project_id
  secret_id = "ci-github-pat"
  replication {
    auto {}
  }
  lifecycle { prevent_destroy = true }
}
# Payload versions are deliberately never managed by Terraform.
resource "google_secret_manager_secret_iam_member" "controller_token" {
  project   = var.project_id
  secret_id = google_secret_manager_secret.controller_token.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.controller.email}"
}
resource "google_secret_manager_secret_iam_member" "github_pat" {
  project   = var.project_id
  secret_id = google_secret_manager_secret.github_pat.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.controller.email}"
}
resource "google_service_account_iam_member" "attach_runner" {
  service_account_id = google_service_account.runner.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.controller.email}"
}

resource "google_project_iam_custom_role" "runner_compute" {
  project     = var.project_id
  role_id     = "ciRunnerProvisioner"
  title       = "CI runner compute lifecycle"
  description = "No Cloud Run, IAM, secret write, or platform state permissions"
  permissions = [
    "compute.instances.create", "compute.instances.delete", "compute.instances.get",
    "compute.instances.setMetadata", "compute.instances.setServiceAccount",
    "compute.instances.setLabels", "compute.instances.setTags",
    "compute.disks.create", "compute.disks.delete", "compute.disks.get", "compute.disks.use",
    "compute.images.useReadOnly", "compute.machineTypes.get", "compute.zones.get",
    "compute.zoneOperations.get", "compute.projects.get", "compute.networks.get",
    "compute.subnetworks.get", "compute.subnetworks.use", "compute.subnetworks.useExternalIp",
  ]
}
resource "google_project_iam_member" "runner_compute" {
  project = var.project_id
  role    = google_project_iam_custom_role.runner_compute.name
  member  = "serviceAccount:${google_service_account.controller.email}"
}
resource "google_project_iam_custom_role" "state" {
  project = var.project_id
  role_id = "ciRunnerState"
  title   = "CI runner state objects"
  permissions = ["storage.buckets.get", "storage.objects.list", "storage.objects.get",
  "storage.objects.create", "storage.objects.update", "storage.objects.delete"]
}
resource "google_storage_bucket_iam_member" "runner_state" {
  bucket = google_storage_bucket.state.name
  role   = google_project_iam_custom_role.state.name
  member = "serviceAccount:${google_service_account.controller.email}"
  condition {
    title = "runner-state-only"
    # Bucket metadata/list is allowed; object content and writes only under runner/.
    expression = "resource.name == 'projects/_/buckets/${var.state_bucket}' || resource.name.startsWith('projects/_/buckets/${var.state_bucket}/objects/${local.runner_prefix}/')"
  }
}
resource "google_project_iam_custom_role" "self_delete" {
  project     = var.project_id
  role_id     = "ciRunnerSelfDelete"
  title       = "CI runner self delete"
  permissions = ["compute.instances.delete"]
}
resource "google_project_iam_member" "self_delete" {
  project = var.project_id
  role    = google_project_iam_custom_role.self_delete.name
  member  = "serviceAccount:${google_service_account.runner.email}"
  condition {
    title      = "single-runner-only"
    expression = "resource.name == 'projects/${var.project_id}/zones/${var.zone}/instances/${local.runner_name}'"
  }
}

output "controller_service_account_email" { value = google_service_account.controller.email }
output "runner_service_account_email" { value = google_service_account.runner.email }
output "runner_subnetwork" { value = google_compute_subnetwork.runner.id }
output "state_bucket" { value = google_storage_bucket.state.name }
output "controller_token_secret_id" { value = google_secret_manager_secret.controller_token.secret_id }
output "github_pat_secret_id" { value = google_secret_manager_secret.github_pat.secret_id }
