# Bucket where dlt lands files before they are loaded into BigQuery.
resource "google_storage_bucket" "pipeline_data" {
  name          = "${var.project_id}-data"
  location      = var.region
  storage_class = "STANDARD"

  # Private: access comes only from IAM, and public access is blocked.
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  # Terraform won't delete the bucket while it still has files in it.
  force_destroy = false

  # Keeps storage from growing without limit.
  lifecycle_rule {
    condition {
      age = 180 # about 6 months
    }
    action {
      type = "Delete"
    }
  }

  # Deleted files can be recovered for 7 days.
  soft_delete_policy {
    retention_duration_seconds = 604800
  }
}

# Lets the agent read, write and delete files in this bucket only.
resource "google_storage_bucket_iam_member" "pipeline_factory_agent" {
  bucket = google_storage_bucket.pipeline_data.name
  role   = "roles/storage.objectUser"
  member = google_service_account.pipeline_factory_agent.member
}
