# Limits how fast files can be downloaded from Cloud Storage to the internet.
# Those downloads cost about $0.12 per GB, so this caps them at roughly $13 a day.
# Uploads and BigQuery loads aren't affected.
resource "google_service_usage_consumer_quota_override" "storage_internet_egress" {
  provider = google-beta

  project        = var.project_id
  service        = "storage.googleapis.com"
  metric         = urlencode("storage.googleapis.com/internet_egress_bandwidth")
  limit          = urlencode("/s/project/region")
  override_value = "10000000" # bits per second, so 10 Mbit/s
  force          = true       # required for a decrease of more than 10%

  dimensions = {
    region = var.region
  }
}
