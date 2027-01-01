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
    Q1 and I2 aren't here, because the data can't answer them.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## Grain and size

    Each source table should have one row per key. Expected on January 1, 2027: 357, 594, 78
    and 42 rows.
    """)
    return


@app.cell
def _(run_query):
    shape = run_query("""
        select 'src__ncd_trkg' as source_table, count(*) as row_count,
            count(distinct concat(ncd_id, '-', ncd_vrsn_num)) as distinct_keys
        from src__ncd_trkg
        union all
        select 'src__ncd_trkg_bnft_xref', count(*),
            count(distinct concat(ncd_id, '-', ncd_vrsn_num, '-', bnft_ctgry_cd))
        from src__ncd_trkg_bnft_xref
        union all
        select 'src__ncd_bnft_ctgry_ref', count(*), count(distinct bnft_ctgry_cd)
        from src__ncd_bnft_ctgry_ref
        union all
        select 'src__ncd_pblctn_ref', count(*), count(distinct pblctn_cd)
        from src__ncd_pblctn_ref
    """)
    shape
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## I1. Should it load every Monday?

    How many policies CMS last updated in each month.
    """)
    return


@app.cell
def _(run_query):
    updates = run_query("""
        select format_datetime('%Y-%m', last_updated_at) as month, count(*) as policies
        from stg__determinations
        where last_updated_at >= '2025-01-01'
        group by month
        order by month
    """)
    updates
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## I3. How few policies is too few?

    The load stops below 300. Policies and versions are the same number, because CMS only
    publishes the latest version.
    """)
    return


@app.cell
def _(run_query):
    policies = run_query("""
        select count(distinct ncd_id) as policies, count(*) as versions,
            max(version_number) as highest_version
        from stg__determinations
    """)
    policies
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## T1. How should retired policies be handled?

    How each retired policy can be recognized. Most have no termination date.
    """)
    return


@app.cell
def _(run_query):
    retired = run_query(r"""
        select
            regexp_contains(title, r'(?i)\bretired\b') as title_says_retired,
            termination_date is not null as has_termination_date,
            is_retired,
            count(*) as policies,
            countif(coverage_level in ('full', 'restricted')) as show_coverage
        from mrt__coverage_determinations
        group by title_says_retired, has_termination_date, is_retired
        order by policies desc
    """)
    retired
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## T1. Retired policies that the title doesn't mention

    Policies whose text says they were removed or retired, but whose title does not. NCD 38
    was found this way, so look for new ones here.
    """)
    return


@app.cell
def _(run_query):
    removed = run_query(r"""
        select ncd_id, title, is_retired, left(indications_and_limitations, 300) as start_of_text
        from mrt__coverage_determinations
        where
            regexp_contains(
                left(indications_and_limitations, 600), r'(?i)(been|was|were) (removed|retired)'
            )
            and not regexp_contains(title, r'(?i)\bretired\b')
        order by ncd_id
    """)
    removed
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## T2. What should "effective date" mean?

    The most common dates. 1966-01-01 looks like a placeholder, and 2023-04-10 was a bulk
    update.
    """)
    return


@app.cell
def _(run_query):
    dates = run_query("""
        select version_effective_date, count(*) as policies,
            countif(termination_date < version_effective_date) as ended_before_it_started
        from mrt__coverage_determinations
        group by version_effective_date
        order by policies desc
        limit 10
    """)
    dates
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## T3. Should old versions be kept?

    Versions saved by the snapshot. In dev this only goes back to the first run, and dev
    tables are deleted after 30 days.
    """)
    return


@app.cell
def _(run_query):
    versions = run_query("""
        select count(*) as saved_versions, count(distinct ncd_id) as policies,
            countif(dbt_valid_to is not null) as ended_versions, min(dbt_valid_from) as first_saved
        from snp__determinations
    """)
    versions
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## T4. What does coverage level 4 mean?

    Every level, then the texts behind level 4.
    """)
    return


@app.cell
def _(run_query):
    levels = run_query("""
        select coverage_level_code, coverage_level, count(*) as policies
        from mrt__coverage_determinations
        group by coverage_level_code, coverage_level
        order by coverage_level_code
    """)
    levels
    return


@app.cell
def _(run_query):
    level_4 = run_query("""
        select ncd_id, title, indications_and_limitations
        from mrt__coverage_determinations
        where coverage_level_code = '4'
    """)
    level_4
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## T5. What does "under review" mean?

    Nearly half of all policies, some of them retired.
    """)
    return


@app.cell
def _(run_query):
    reviews = run_query("""
        select is_under_review, is_retired, count(*) as policies
        from mrt__coverage_determinations
        group by is_under_review, is_retired
        order by is_under_review, is_retired
    """)
    reviews
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## T6. What should happen to policies with no benefit category?

    Policies missing from the categories table.
    """)
    return


@app.cell
def _(run_query):
    no_category = run_query("""
        select determinations.ncd_id, determinations.title
        from mrt__coverage_determinations as determinations
        left join mrt__coverage_determination_categories as categories
            on determinations.ncd_id = categories.ncd_id
        where categories.ncd_id is null
        order by determinations.ncd_id
    """)
    no_category
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## T7. Should a policy count once per category?

    The policies with the most categories.
    """)
    return


@app.cell
def _(run_query):
    many_categories = run_query("""
        select determinations.ncd_id, determinations.title, count(*) as categories
        from mrt__coverage_determinations as determinations
        inner join mrt__coverage_determination_categories as categories
            on determinations.ncd_id = categories.ncd_id
        group by determinations.ncd_id, determinations.title
        having count(*) > 1
        order by categories desc
    """)
    many_categories
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## T8. Should the policy text keep its HTML?

    How many coverage texts contain HTML, and how many hold whole tables.
    """)
    return


@app.cell
def _(run_query):
    html = run_query("""
        select count(*) as policies,
            countif(regexp_contains(indications_and_limitations, r'<[a-zA-Z]')) as with_html,
            countif(regexp_contains(indications_and_limitations, r'(?i)<table')) as with_tables,
            countif(indications_and_limitations is null) as no_coverage_text,
            countif(item_description is null) as no_description
        from mrt__coverage_determinations
    """)
    html
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## T9. Which unused columns are worth adding?

    How many policies have something in each column that's left out.
    """)
    return


@app.cell
def _(run_query):
    unused = run_query("""
        select
            countif(trim(rev_hstry) != '') as revision_history,
            countif(trim(trnsmtl_url) != '') as notice_links,
            countif(trim(ncd_keyword) != '') as keywords,
            countif(trim(xref_txt) != '') as related_policies,
            countif(lower(ncd_lab) = 'true') as lab_tests
        from src__ncd_trkg
    """)
    unused
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## Is the manual's name worth keeping?

    Not a question for the owner. Nearly every policy is in the same manual.
    """)
    return


@app.cell
def _(run_query):
    manuals = run_query("""
        select publication_title, count(*) as policies
        from mrt__coverage_determinations
        group by publication_title
        order by policies desc
    """)
    manuals
    return


if __name__ == "__main__":
    app.run()
