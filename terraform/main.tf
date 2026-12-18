# Platform deployment only: runner lifecycle has a separate root and state.
module "cloud_run_controller" {
  source                       = "./cloud-run-controller"
  project_id                   = var.project_id
  region                       = var.region
  zone                         = var.zone
  environment                  = var.environment
  controller_image             = var.controller_image
  service_account_email        = var.controller_service_account_email
  runner_service_account_email = var.runner_service_account_email
  github_org                   = var.github_org
  github_repo                  = var.github_repo
  state_bucket                 = var.state_bucket
  runner_subnetwork            = var.runner_subnetwork
  controller_token_secret_id   = var.controller_token_secret_id
  github_pat_secret_id         = var.github_pat_secret_id
  trusted_workflows_approved   = var.trusted_workflows_approved
  approved_workload_sha        = var.approved_workload_sha
  approved_workflow_sha        = var.approved_workflow_sha
  approved_trail_workflow_sha  = var.approved_trail_workflow_sha
}
module "monitoring" {
  source                = "./monitoring"
  project_id            = var.project_id
  notification_channels = var.notification_channels
}
output "controller_url" {
  value = module.cloud_run_controller.controller_url
}
