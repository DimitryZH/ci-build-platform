# Minimal environment preparation: one private regional repository.
resource "google_artifact_registry_repository" "controller_images" {
  project       = var.project_id
  location      = var.region
  repository_id = "ci-platform"
  description   = "Verified CI platform controller images"
  format        = "DOCKER"
  mode          = "STANDARD_REPOSITORY"

  docker_config {
    immutable_tags = true
  }

  lifecycle {
    prevent_destroy = true
  }
}
