terraform {
  required_version = ">= 1.7.5"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.45"
    }
  }
  # Starts with fresh local state; preserve this separately after approved apply.
}
provider "google" {
  project = var.project_id
  region  = var.region
}
