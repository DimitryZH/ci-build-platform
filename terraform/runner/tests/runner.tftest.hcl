# Offline plan only: the mock provider cannot contact GCP or allocate a runner.
mock_provider "google" {}

variables {
  project_id            = "offline-project"
  service_account_email = "ci-runner@offline-project.iam.gserviceaccount.com"
  subnetwork            = "projects/offline-project/regions/us-central1/subnetworks/runner"
  github_org            = "DimitryZH"
  github_repo           = "ci-build-platform"
  registration_token    = "offline-registration-token"
  removal_token         = "offline-removal-token"
}

run "shared_singleton_8gib" {
  command = plan

  assert {
    condition     = google_compute_instance.runner.machine_type == "e2-standard-2"
    error_message = "The shared runner must use the owner-approved 2 vCPU / 8 GiB machine type."
  }

  assert {
    condition = (
      google_compute_instance.runner.name == "ci-runner-dev" &&
      google_compute_instance.runner.boot_disk[0].auto_delete &&
      google_compute_instance.runner.boot_disk[0].initialize_params[0].size == 30 &&
      google_compute_instance.runner.boot_disk[0].initialize_params[0].type == "pd-standard"
    )
    error_message = "Keep the singleton name, 30GB pd-standard disk and automatic boot-disk deletion."
  }

  assert {
    condition = (
      length(google_compute_instance.runner.network_interface) == 1 &&
      length(google_compute_instance.runner.network_interface[0].access_config) == 1 &&
      google_compute_instance.runner.network_interface[0].subnetwork == var.subnetwork &&
      google_compute_instance.runner.service_account[0].email == var.service_account_email
    )
    error_message = "Keep existing subnetwork, one ephemeral IP and the existing runner identity."
  }

  assert {
    condition = (
      !google_compute_instance.runner.scheduling[0].automatic_restart &&
      google_compute_instance.runner.scheduling[0].on_host_maintenance == "MIGRATE" &&
      google_compute_instance.runner.scheduling[0].provisioning_model == "STANDARD" &&
      google_compute_instance.runner.scheduling[0].instance_termination_action == "DELETE" &&
      google_compute_instance.runner.scheduling[0].max_run_duration[0].seconds == 5400
    )
    error_message = "Keep the existing standard-VM lifecycle and independent 90-minute DELETE deadline."
  }

  assert {
    condition = (
      google_compute_instance.runner.shielded_instance_config[0].enable_secure_boot &&
      google_compute_instance.runner.shielded_instance_config[0].enable_vtpm &&
      google_compute_instance.runner.shielded_instance_config[0].enable_integrity_monitoring
    )
    error_message = "Keep the existing shielded-instance protections."
  }
}
