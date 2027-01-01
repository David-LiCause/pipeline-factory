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
    # Profile: {AREA}

    The evidence behind each question in `pipelines/{AREA}/README.md`, read from `{DATASET}`.
    Q1, C2, C10 and C11 aren't here, because the data can't answer them.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## C3. How few trials is too few?

    The table should have one row per trial. On January 1, 2027 there were 3,913. The load
    stops below 3,500.
    """)
    return


@app.cell
def _(run_query):
    shape = run_query("""
        select count(*) as row_count, count(distinct nct_id) as distinct_keys
        from src__studies
    """)
    shape
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## C1. Which trials count as sepsis trials?

    How many trials mention sepsis, then the most common conditions of those that don't.
    """)
    return


@app.cell
def _(run_query):
    mentions = run_query("""
        select mentions_sepsis, count(*) as trials, countif(is_open) as open_trials
        from mrt__trials
        group by mentions_sepsis
        order by mentions_sepsis
    """)
    mentions
    return


@app.cell
def _(run_query):
    related_conditions = run_query("""
        select conditions.condition_name, count(*) as trials
        from mrt__trial_conditions as conditions
        inner join mrt__trials as trials on conditions.nct_id = trials.nct_id
        where not trials.mentions_sepsis
        group by conditions.condition_name
        order by trials desc
        limit 10
    """)
    related_conditions
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## C4. What should the history record?

    What the snapshot has saved so far. In dev that only goes back 30 days.
    """)
    return


@app.cell
def _(run_query):
    versions = run_query("""
        select count(*) as saved_versions, count(distinct nct_id) as trials,
            countif(dbt_is_deleted = 'True') as removals, min(dbt_valid_from) as first_saved
        from snp__trials
    """)
    versions
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## C5. When is a trial open?

    Trials by status, and how many of each were due to finish before this month.
    """)
    return


@app.cell
def _(run_query):
    statuses = run_query("""
        select overall_status, count(*) as trials, countif(is_open) as open_trials,
            countif(last_day(completion_date) < current_date()) as overdue
        from mrt__trials
        group by overall_status
        order by trials desc
    """)
    statuses
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## C6. How should dates with only a month be handled?

    Dates in the source that have only a year and month.
    """)
    return


@app.cell
def _(run_query):
    month_only = run_query("""
        select
            count(*) as trials,
            countif(
                length(protocol_section__status_module__start_date_struct__date) = 7
            ) as start_dates,
            countif(
                length(protocol_section__status_module__completion_date_struct__date) = 7
            ) as completion_dates
        from src__studies
    """)
    month_only
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## C7. Can enrollment be added up?

    Real numbers and estimates, and how many are 0.
    """)
    return


@app.cell
def _(run_query):
    enrollment = run_query("""
        select enrollment_type, count(*) as trials, sum(enrollment_count) as people,
            countif(enrollment_count = 0) as with_0
        from mrt__trials
        group by enrollment_type
        order by trials desc
    """)
    enrollment
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## C8. Should conditions be grouped?

    How many names there are, then different spellings of sepsis.
    """)
    return


@app.cell
def _(run_query):
    condition_names = run_query("""
        select count(distinct condition_name) as names,
            count(distinct lower(condition_name)) as names_ignoring_case
        from mrt__trial_conditions
    """)
    condition_names
    return


@app.cell
def _(run_query):
    sepsis_names = run_query("""
        select condition_name, count(*) as trials
        from mrt__trial_conditions
        where lower(condition_name) like '%sepsis%'
        group by condition_name
        order by trials desc
        limit 10
    """)
    sepsis_names
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## C9. Do observational studies count as trials?

    Trials by type.
    """)
    return


@app.cell
def _(run_query):
    study_types = run_query("""
        select study_type, count(*) as trials, countif(is_open) as open_trials
        from mrt__trials
        group by study_type
        order by trials desc
    """)
    study_types
    return


if __name__ == "__main__":
    app.run()
