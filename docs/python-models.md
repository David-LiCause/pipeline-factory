# Python models: the plan

**Status: not set up.** Don't build any of this until a pipeline needs a Python model.

The plan comes from "Python models in dbt (later)" in
[`scratchpad_project_structure.md`](scratchpad_project_structure.md), which wins if the two differ. Lines marked
**(docs)** or **(repo)** aren't in it. They come from official docs or this repo's code, checked on 2027-01-01 but not
tried, so check them again before building.

## When to use Python

| Work | Where it goes |
| --- | --- |
| Almost everything | SQL, the default |
| Work on data already in BigQuery that SQL handles badly, such as machine learning | A dbt Python model |
| Calls to outside services, such as LLMs | A plain Python step, not dbt |
| Web scraping | Ingestion |

## Step 1: BigQuery DataFrames

Set `submission_method="bigframes"`. dbt runs each model in a Colab Enterprise notebook, which turns most of the Python
into BigQuery SQL. **(docs)** It needs dbt-bigquery 1.10, or [1.10.1][changelog] to run as a service account the way we do
locally. We have 1.12.5.

**1. One Terraform change,** which the owner makes and applies. The details are **(docs)**, from [Google][google] and [dbt][dbt]:

- **APIs to add:** Vertex AI, Compute Engine and Dataform. BigQuery, Cloud Storage and IAM are already on.
- **Roles to add for the agent's service account:** Colab Enterprise User, Service Account User on itself, and Storage
  Admin on the bucket, where it now has Storage Object User. The docs also ask for BigQuery User. Its current BigQuery
  roles may be enough.
- **Role name:** Google's dbt page says `roles/colabEnterprise.user`, but dbt and [Google's Colab page][colab] say
  `roles/aiplatform.colabEnterpriseUser`. Confirm it first.
- **A notebook template:** Colab Enterprise User [can't create one][colab], so the owner has to, or grant that permission.

**2. Check that a spend cap covers the cost.** As things stand, one may not **(docs)**:

- **Notebook time:** the default runtime is billed [as BigQuery][pricing], which [can't have a spend cap][caps]. Other
  runtimes are billed under Gemini platform SKUs. The $5 Vertex AI cap may cover those, but confirm it.
- **Queries:** billed as normal, and the daily query limit in `quotas.tf` applies. The 5 GiB limit per query in
  `profiles.yml` isn't passed to the notebook **(repo)**.
- **The budget** in `budgets.tf` only sends emails.

**3. Define the conventions and a template.** Neither is written yet. They have to allow for:

- **Connection settings:** `compute_region` and `gcs_bucket` go in `shared/transform/profiles.yml`. **(docs)**
- **Tables only:** Python models [can't be views][python], which is what our `stg` models are by default. **(docs)**
- **Tests:** data tests work, but dbt's [unit tests only cover SQL models][unit]. **(docs)**
- **Files:** dbt saves code and logs under `<dataset>/<model>.py`, which doesn't match our bucket layout. **(repo)**
- **Packages:** if dbt creates the notebook template, it has no internet access. Check that `packages` still installs. **(repo)**

## Step 2: Dataproc (Spark)

Only if a model outgrows step 1. First check the current dbt and Google docs for an easier way, because the examples below
are over a year old. Then start from the `hcpc` repo:

- **Models that install their own packages:** each runs `pip install` when it starts, such as
  `stg_ingest_nppes_npi_registry.py` in `src/data_pipelines/dbt_data_pipeline/models/staging/`. It's deleted, but still in
  the git history at `914972b5^`. The dbt connection settings for Dataproc aren't in the repo.
- **Packages built ahead of time:** `src/data_pipelines/dbt_athena/util/athena_pyspark_env_packaging/`. This is for AWS
  Athena, so only the approach carries over.

**(docs)** For serverless Spark, dbt now points to a [custom container image][dbt] for packages. Google now calls Dataproc
[Managed Service for Apache Spark][spark]. It [can't have a spend cap][caps] either.

## What has to change in this repo

- **Allow `.py` models.** `standards/conformance-tests/test_pipeline.py` only allows `.sql` and `.yml` in `transform/models/`.
- **Add a place for a plain Python step.** `shared/run.py` only knows ingest, transform and export.

**Open decision for the owner:** where does a plain Python step live, and when does it run?

[changelog]: https://github.com/dbt-labs/dbt-adapters/blob/main/dbt-bigquery/CHANGELOG.md
[google]: https://docs.cloud.google.com/bigquery/docs/dataframes-dbt
[dbt]: https://docs.getdbt.com/reference/resource-configs/bigquery-python-model-configuration
[colab]: https://docs.cloud.google.com/colab/docs/runtimes
[pricing]: https://cloud.google.com/bigquery/pricing
[caps]: https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps
[python]: https://docs.getdbt.com/docs/build/python-models
[unit]: https://docs.getdbt.com/docs/build/unit-tests
[spark]: https://docs.cloud.google.com/dataproc-serverless/docs/overview
