output "pipeline_factory_agent_email" {
  description = "Email of the agent's service account."
  value       = google_service_account.pipeline_factory_agent.email
}
