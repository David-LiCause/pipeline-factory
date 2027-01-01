import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import sys

    import marimo as mo
    from dotenv import load_dotenv
    from google.cloud import bigquery

    # Lets the notebook import the repo's code, wherever marimo was started from.
    ROOT = next(p for p in mo.notebook_dir().parents if (p / "pyproject.toml").exists())
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    from shared.clients.google import google_credentials
    from shared.settings import REGION, Run, setting

    load_dotenv(ROOT / ".env")
    return REGION, Run, bigquery, google_credentials, mo, setting


@app.cell
def _(Run, mo):
    # The folder name is the project area, which is also the pipeline name.
    AREA = mo.notebook_dir().name
    DATASET = Run(AREA, env="dev").dataset
    return AREA, DATASET


@app.cell
def _(DATASET, REGION, bigquery, google_credentials, setting):
    # Logs in as the agent service account. Table names without a dataset resolve to DATASET.
    _project = setting("GCP_PROJECT_ID")
    client = bigquery.Client(
        project=_project,
        credentials=google_credentials(),
        location=REGION,
        default_query_job_config=bigquery.QueryJobConfig(
            default_dataset=f"{_project}.{DATASET}",
            maximum_bytes_billed=5 * 1024**3,  # 5 GiB per query
        ),
    )

    def run_query(sql: str):
        """Run one SELECT and return a pandas DataFrame. Anything that writes is refused."""
        # A dry run is free, and says what kind of statement this is and how much it would scan.
        plan = client.query(sql, job_config=bigquery.QueryJobConfig(dry_run=True))
        if plan.statement_type != "SELECT":
            raise ValueError(f"Only SELECT is allowed here, not {plan.statement_type}.")
        print(f"Scans {plan.total_bytes_processed / 1024**2:,.1f} MiB")
        return client.query(sql).to_dataframe(create_bqstorage_client=False)

    return (run_query,)


@app.cell(hide_code=True)
def _(AREA, DATASET, mo):
    mo.md(f"""
    # {AREA}

    Reading from `{DATASET}`.
    """)
    return


@app.cell
def _(run_query):
    # Example: the tables in this dataset.
    tables = run_query("""
        select table_name, table_type, creation_time
        from INFORMATION_SCHEMA.TABLES
        order by table_name
    """)
    tables
    return


if __name__ == "__main__":
    app.run()
