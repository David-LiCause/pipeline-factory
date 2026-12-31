output "pipeline_factory_agent_email" {
  description = "Email of the agent's service account."
  value       = google_service_account.pipeline_factory_agent.email
}

output "pipeline_data_bucket" {
  description = "Name of the bucket that holds pipeline files."
  value       = google_storage_bucket.pipeline_data.name
}

output "github_workload_identity_provider" {
  description = "Provider ID for the google-github-actions/auth step. Not a secret."
  value       = google_iam_workload_identity_pool_provider.github.name
}
