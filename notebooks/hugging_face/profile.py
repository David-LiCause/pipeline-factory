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
    Q1 and H9 aren't here, because the data can't answer them.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## H3. How many rows are too few?

    Each table should have one row per repo. On January 1, 2027 there were 326,894 models,
    283,508 datasets and 16,416 Spaces. The load stops below 260,000, 210,000 and 13,000.
    """)
    return


@app.cell
def _(run_query):
    shape = run_query("""
        select 'src__models' as source_table, count(*) as row_count,
            count(distinct id) as distinct_keys
        from src__models
        union all
        select 'src__datasets', count(*), count(distinct id)
        from src__datasets
        union all
        select 'src__spaces', count(*), count(distinct id)
        from src__spaces
    """)
    shape
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## H1. Should it keep a history?

    Rows a snapshot would save each week: the summary, or every repo. Then what it has saved
    so far. In dev that only goes back 30 days.
    """)
    return


@app.cell
def _(run_query):
    sizes = run_query("""
        select
            (select count(*) from mrt__repo_summary) as summary_rows,
            (select count(*) from mrt__repos) as repo_rows
    """)
    sizes
    return


@app.cell
def _(run_query):
    versions = run_query("""
        select count(*) as saved_versions, count(distinct repo_summary_key) as summary_rows,
            min(dbt_valid_from) as first_saved
        from snp__repo_summary
    """)
    versions
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## H2. What makes a repo "active"?

    How many repos reach each limit, and how many only reach one.
    """)
    return


@app.cell
def _(run_query):
    limits = run_query("""
        select repo_type, count(*) as repos,
            countif(downloads_30d >= 100 and likes < 5) as only_by_downloads,
            countif(likes >= 5 and coalesce(downloads_30d, 0) < 100) as only_by_likes
        from mrt__repos
        group by repo_type
        order by repo_type
    """)
    limits
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## H4. What should happen to repos with no task?

    Their share of repos and of downloads.
    """)
    return


@app.cell
def _(run_query):
    no_task = run_query("""
        select repo_type, count(*) as repos,
            round(countif(task = 'No task given') / count(*), 3) as share_of_repos,
            round(
                sum(if(task = 'No task given', downloads_30d, 0)) / sum(downloads_30d), 3
            ) as share_of_downloads
        from mrt__repos
        where repo_type != 'space'
        group by repo_type
        order by repo_type
    """)
    no_task
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## H5. Which task should a dataset with several count under?

    How many tasks datasets have, then the tasks that gain the most when a dataset counts
    under each one, not only the first.
    """)
    return


@app.cell
def _(run_query):
    tasks_per_dataset = run_query("""
        select tasks, count(*) as datasets
        from (
            select repo_id, countif(task != 'No task given') as tasks
            from int__repo_tasks
            where repo_type = 'dataset'
            group by repo_id
        )
        group by tasks
        order by tasks
    """)
    tasks_per_dataset
    return


@app.cell
def _(run_query):
    first_or_each = run_query("""
        select summary.task, summary.repo_count as under_each_task,
            count(repos.repo_id) as under_first_task_only
        from mrt__repo_summary as summary
        left join mrt__repos as repos
            on summary.repo_type = repos.repo_type and summary.task = repos.task
        where summary.repo_type = 'dataset'
        group by summary.task, summary.repo_count
        order by summary.repo_count - count(repos.repo_id) desc
        limit 10
    """)
    first_or_each
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## H6. Should Spaces be in the summary?

    Spaces have no task or downloads, so they would be a single row.
    """)
    return


@app.cell
def _(run_query):
    spaces = run_query("""
        select count(*) as spaces, count(task) as with_a_task,
            count(downloads_30d) as with_downloads
        from mrt__repos
        where repo_type = 'space'
    """)
    spaces
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## H7. Which download number should people use?

    The most downloaded repos in the last 30 days, next to their all-time count.
    """)
    return


@app.cell
def _(run_query):
    downloads = run_query("""
        select repo_type, repo_id, task, downloads_30d, downloads_all_time
        from mrt__repos
        order by downloads_30d desc
        limit 10
    """)
    downloads
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## H8. Are any dropped fields needed?

    How many repos have something in each field that reaches no finished table.
    """)
    return


@app.cell
def _(run_query):
    unused_models = run_query("""
        select count(*) as models, count(library_name) as with_a_library, countif(is_gated) as gated
        from stg__models
    """)
    unused_models
    return


@app.cell
def _(run_query):
    unused_spaces = run_query("""
        select sdk, count(*) as spaces
        from stg__spaces
        group by sdk
        order by spaces desc
    """)
    unused_spaces
    return


if __name__ == "__main__":
    app.run()
