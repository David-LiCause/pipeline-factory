# APIs the pipelines and Terraform depend on. Other files enable the ones only they need.
# This doesn't stop other APIs from being enabled.
resource "google_project_service" "core" {
  for_each = toset([
    "bigquery.googleapis.com",
    "bigquerystorage.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "iam.googleapis.com",
    "storage.googleapis.com",
  ])

  service            = each.value
  disable_on_destroy = false
}
