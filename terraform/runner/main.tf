# Shared singleton capacity for every profile: 2 vCPU / 8 GiB, not cartservice-only.
resource "google_compute_instance" "runner" {
  project      = var.project_id
  name         = "ci-runner-${var.environment}"
  machine_type = "e2-standard-2"
  zone         = var.zone
  labels       = { component = "ci-runner", environment = var.environment }
  boot_disk {
    auto_delete = true
    initialize_params {
      image = "projects/ubuntu-os-cloud/global/images/family/ubuntu-2204-lts"
      size  = 30
      type  = "pd-standard"
    }
  }
  network_interface {
    subnetwork = var.subnetwork
    access_config {}
  }
  service_account {
    email  = var.service_account_email
    scopes = ["cloud-platform"]
  }
  metadata = {
    block-project-ssh-keys = "true"
    enable-oslogin         = "TRUE"
    startup-script = templatefile("${path.module}/../../runner/startup-script.sh", {
      github_org         = var.github_org
      github_repo        = var.github_repo
      registration_token = var.registration_token
      removal_token      = var.removal_token
      runner_name        = "gce-runner-${var.environment}"
    })
  }
  shielded_instance_config {
    enable_secure_boot          = true
    enable_vtpm                 = true
    enable_integrity_monitoring = true
  }
  # Standard E2 requires live migration; the DELETE deadline is independent.
  scheduling {
    automatic_restart           = false
    on_host_maintenance         = "MIGRATE"
    provisioning_model          = "STANDARD"
    instance_termination_action = "DELETE"
    max_run_duration { seconds = 5400 }
  }
}
