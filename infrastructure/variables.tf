variable "project_id" {
  description = "GCP project that holds the pipelines."
  type        = string
}

variable "region" {
  description = "Region for the storage bucket. BigQuery datasets should use the same one."
  type        = string
  default     = "us-central1"
}
