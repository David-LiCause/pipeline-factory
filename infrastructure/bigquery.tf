# One prod and one dev dataset per pipeline. Add a pipeline's name here to create its pair.
locals {
  pipelines = toset(["cms_medicare_ncd", "clinicaltrials_gov", "hugging_face"])

  # Pipelines that merge rows. dlt stages the new rows in a separate dataset before merging them.
  merge_pipelines = toset(["clinicaltrials_gov"])
}

resource "google_bigquery_dataset" "prod" {
  for_each = local.pipelines

  dataset_id  = each.key
  description = "Production tables for the ${each.key} pipeline."
  location    = var.region

  # Terraform won't delete the dataset while it still has tables in it.
  delete_contents_on_destroy = false
}

resource "google_bigquery_dataset" "dev" {
  for_each = local.pipelines

  dataset_id  = "${each.key}_dev"
  description = "Development tables for the ${each.key} pipeline. Tables are deleted after 30 days."
  location    = var.region

  default_table_expiration_ms = 30 * 24 * 60 * 60 * 1000 # 30 days
  delete_contents_on_destroy  = false
}

# dlt expects these names: the target dataset's name followed by _staging.
resource "google_bigquery_dataset" "prod_staging" {
  for_each = local.merge_pipelines

  dataset_id  = "${each.key}_staging"
  description = "Rows dlt is about to merge into ${each.key}."
  location    = var.region

  delete_contents_on_destroy = false
}

resource "google_bigquery_dataset" "dev_staging" {
  for_each = local.merge_pipelines

  dataset_id  = "${each.key}_dev_staging"
  description = "Rows dlt is about to merge into ${each.key}_dev. Tables are deleted after 30 days."
  location    = var.region

  default_table_expiration_ms = 30 * 24 * 60 * 60 * 1000 # 30 days
  delete_contents_on_destroy  = false
}

# Tables and views dbt builds from each pipeline's raw data.
resource "google_bigquery_dataset" "prod_dbt" {
  for_each = local.pipelines

  dataset_id  = "${each.key}_dbt"
  description = "Production dbt models for the ${each.key} pipeline."
  location    = var.region

  delete_contents_on_destroy = false
}

resource "google_bigquery_dataset" "dev_dbt" {
  for_each = local.pipelines

  dataset_id  = "${each.key}_dbt_dev"
  description = "Development dbt models for the ${each.key} pipeline. Tables are deleted after 30 days."
  location    = var.region

  default_table_expiration_ms = 30 * 24 * 60 * 60 * 1000 # 30 days
  delete_contents_on_destroy  = false
}
