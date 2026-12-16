variable "project_id" { type = string }
variable "region" { default = "us-central1" }
variable "zone" { default = "us-central1-a" }
variable "environment" { default = "dev" }
variable "state_bucket" { type = string }
variable "subnet_cidr" { default = "10.70.0.0/24" }
