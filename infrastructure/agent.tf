# Service account used by the coding agent to develop and run pipelines.
# It can work with BigQuery data. It can't manage billing, APIs, quotas or permissions.
resource "google_service_account" "pipeline_factory_agent" {
  account_id   = "pipeline-factory-agent"
  display_name = "Pipeline Factory agent"
  description  = "Develops and runs pipelines. No project administration access."
}

# google_project_iam_member only adds these roles. It leaves all other project access unchanged.
resource "google_project_iam_member" "pipeline_factory_agent" {
  for_each = toset([
    "roles/bigquery.jobUser",         # run queries and load jobs
    "roles/bigquery.dataEditor",      # create and change datasets and tables
    "roles/bigquery.readSessionUser", # faster reads through the Storage API
  ])

  project = var.project_id
  role    = each.value
  member  = google_service_account.pipeline_factory_agent.member
}

# Lets the developer run pipelines locally as this service account, without a key file.
resource "google_service_account_iam_member" "developer" {
  service_account_id = google_service_account.pipeline_factory_agent.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = "user:${var.developer_email}"
}
