# Infrastructure: guidelines for coding agents

**Don't change anything in this folder.** The repo owner makes all Terraform changes by hand.

## Rules

- Don't edit, add or delete files here, and don't run `terraform` commands.
- Don't create or change cloud resources another way, such as with `gcloud`, the console or an API.
- Don't work around a limit or a permission error. Stop and report it.
- If a pipeline needs an infrastructure change, describe what it needs and why in the pull request.
- Never commit keys, `.env`, `*.tfvars` or Terraform state. This repo is meant to be public, so keep
  project IDs, account IDs and email addresses out of code, docs and logs too.

Reading these files to understand the setup is fine.

## What's set up

- **BigQuery:** each pipeline has a prod dataset and a dev dataset ending in `_dev`. Tables in dev are
  deleted after 30 days.
- **Cloud Storage:** one private bucket for files on their way into BigQuery. Files are deleted after
  180 days, so don't use it as permanent storage.
- **Region:** everything is in `us-central1`. New datasets must be too, or loads from the bucket fail.
- **Agent service account:** can work with BigQuery data and with files in the bucket. It isn't meant to
  manage infrastructure, permissions, billing or quotas.
- **GitHub Actions:** logs in to Google Cloud without a stored key, and only from `main`.

## Working within the limits

- **Write to dev.** Only scheduled runs on `main` write to prod.
- **BigQuery has a daily query limit** for the whole project. When it's used up, every query fails until
  midnight Pacific. Select only the columns you need and filter on partitions. `LIMIT` usually doesn't
  reduce what a query scans.
- **Downloads from the bucket are slow on purpose.** Query the data in BigQuery instead.
- **Make reruns safe.** Running a pipeline twice shouldn't create duplicates.
