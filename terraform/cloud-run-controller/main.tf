resource "google_cloud_run_service" "runner_controller" {
  project  = var.project_id
  name     = "ci-runner-controller"
  location = var.region
  lifecycle {
    precondition {
      condition     = !var.trusted_workflows_approved || (can(regex("^[0-9a-f]{40}$", var.approved_workload_sha)) && can(regex("^[0-9a-f]{40}$", var.approved_workflow_sha)))
      error_message = "Owner-reviewed workflow and workload SHAs must be pinned before opening the execution gate."
    }
  }
  template {
    metadata {
      annotations = {
        "autoscaling.knative.dev/minScale" = "0"
        "autoscaling.knative.dev/maxScale" = "1"
      }
    }
    spec {
      service_account_name  = var.service_account_email
      container_concurrency = 1
      timeout_seconds       = 900
      containers {
        image = var.controller_image
        ports { container_port = 8080 }
        resources {
          limits = { cpu = "1000m", memory = "1Gi" }
        }
        dynamic "env" {
          for_each = {
            PROJECT_ID                   = var.project_id
            RUNNER_STATE_BUCKET          = var.state_bucket
            RUNNER_STATE_PREFIX          = "runner/${var.environment}"
            TF_VAR_project_id            = var.project_id
            TF_VAR_region                = var.region
            TF_VAR_zone                  = var.zone
            TF_VAR_environment           = var.environment
            TF_VAR_service_account_email = var.runner_service_account_email
            TF_VAR_subnetwork            = var.runner_subnetwork
            TF_VAR_github_org            = var.github_org
            TF_VAR_github_repo           = var.github_repo
            TRUSTED_WORKFLOWS_APPROVED   = tostring(var.trusted_workflows_approved)
            APPROVED_WORKLOAD_SHA        = var.approved_workload_sha
            APPROVED_WORKFLOW_SHA        = var.approved_workflow_sha
            APPROVED_TRAIL_WORKFLOW_SHA  = var.approved_trail_workflow_sha
          }
          content {
            name  = env.key
            value = env.value
          }
        }
        dynamic "env" {
          for_each = {
            GITHUB_CONTROLLER_TOKEN = var.controller_token_secret_id
            GITHUB_PAT              = var.github_pat_secret_id
          }
          content {
            name = env.key
            value_from {
              secret_key_ref {
                name = env.value
                key  = "latest"
              }
            }
          }
        }
      }
    }
  }
  traffic {
    percent         = 100
    latest_revision = true
  }
}
# Existing shared-token application authentication; public ingress needs owner review.
resource "google_cloud_run_service_iam_member" "public_invoker" {
  project  = var.project_id
  service  = google_cloud_run_service.runner_controller.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}
