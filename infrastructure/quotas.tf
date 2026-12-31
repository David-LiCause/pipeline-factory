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

# Main cost limit: how much data BigQuery queries can scan per day, across the whole project.
# About 952 GiB a month, which stays inside the free 1 TiB.
resource "google_service_usage_consumer_quota_override" "bigquery_daily_query" {
  provider = google-beta

  project        = var.project_id
  service        = "bigquery.googleapis.com"
  metric         = urlencode("bigquery.googleapis.com/quota/query/usage")
  limit          = urlencode("/d/project")
  override_value = "31457" # MiB, so about 30.7 GiB
}

# Turns off BigQuery's paid AI functions.
resource "google_service_usage_consumer_quota_override" "bigquery_ai_tokens" {
  provider = google-beta
  for_each = toset(["ai_input_tokens", "ai_output_tokens"])

  project        = var.project_id
  service        = "bigquery.googleapis.com"
  metric         = urlencode("bigquery.googleapis.com/quota/query/${each.key}")
  limit          = urlencode("/d/project")
  override_value = "0"
}
