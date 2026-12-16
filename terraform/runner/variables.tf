variable "project_id" { type = string }
variable "region" { default = "us-central1" }
variable "zone" { default = "us-central1-a" }
variable "environment" { default = "dev" }
variable "service_account_email" { type = string }
variable "subnetwork" { type = string }
variable "github_org" { type = string }
variable "github_repo" { type = string }
variable "registration_token" {
  type      = string
  sensitive = true
}
variable "removal_token" {
  type      = string
  sensitive = true
}
