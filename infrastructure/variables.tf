variable "project_id" {
  description = "GCP project that holds the pipelines."
  type        = string
}

variable "region" {
  description = "Region for the storage bucket. BigQuery datasets should use the same one."
  type        = string
  default     = "us-central1"
}

variable "billing_account_id" {
  description = "Billing account the budgets belong to. Set it in terraform.tfvars, which is not committed."
  type        = string
}
