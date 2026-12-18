variable "project_id" { type = string }
variable "region" { default = "us-central1" }
variable "zone" { default = "us-central1-a" }
variable "environment" { default = "dev" }
variable "github_org" { type = string }
variable "github_repo" { type = string }
variable "runner_service_account_email" { type = string }
variable "controller_service_account_email" { type = string }
variable "state_bucket" { type = string }
variable "runner_subnetwork" { type = string }
variable "controller_token_secret_id" { type = string }
variable "github_pat_secret_id" { type = string }
variable "controller_image" {
  type = string
  validation {
    condition     = can(regex("@sha256:[0-9a-f]{64}$", var.controller_image))
    error_message = "Use a reviewed controller image pinned by SHA-256 digest."
  }
}
variable "trusted_workflows_approved" {
  type        = bool
  default     = false
  description = "Remain false until enforceable GitHub trusted-workflow isolation is reviewed."
}
variable "notification_channels" {
  type    = list(string)
  default = []
}
variable "approved_workload_sha" {
  type        = string
  default     = ""
  description = "Owner-reviewed exact platform workload commit; empty keeps provisioning fail-closed."
  validation {
    condition     = var.approved_workload_sha == "" || can(regex("^[0-9a-f]{40}$", var.approved_workload_sha))
    error_message = "Select a full lowercase reviewed commit SHA."
  }
}
variable "approved_workflow_sha" {
  type        = string
  default     = ""
  description = "Owner-reviewed workflow commit on main; independent of the selected workload."
  validation {
    condition     = var.approved_workflow_sha == "" || can(regex("^[0-9a-f]{40}$", var.approved_workflow_sha))
    error_message = "Select a full lowercase reviewed workflow commit SHA."
  }
}
variable "approved_trail_workflow_sha" {
  type        = string
  default     = ""
  description = "Reviewed frontend workflow commit on main; empty disables Trail Supply capacity."
  validation {
    condition     = var.approved_trail_workflow_sha == "" || can(regex("^[0-9a-f]{40}$", var.approved_trail_workflow_sha))
    error_message = "Select a full lowercase reviewed workflow commit SHA."
  }
}
