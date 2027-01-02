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
def _(mo):
    mo.md("""
    # Profile: hugging_face

    The evidence behind each open question in
    `pipelines/hugging_face/README.md`, read from the dev dataset.
    Sections are named after the questions. Running all of it scans about 6 GiB the first time.
    """)
    return


@app.cell
def _():
    # Every asset in the latest catalog, with the columns most questions need.
    EVERY = """(
        select 'model' as asset_type, _id, author, likes, downloads, last_modified
        from src__models
        union all
        select 'dataset', _id, author, likes, downloads, last_modified from src__datasets
        union all
        select 'space', _id, author, likes, null, last_modified from src__spaces
    )"""
    return (EVERY,)


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## Grain, empty values and odd values

    `_id` is unique in datasets and Spaces. hub-stats lists 13 models
    twice (D1). No asset is missing an author or a number, apart from downloads, which no Space has.
    """)
    return


@app.cell
def _(run_query, EVERY):
    grain = run_query(f"""
        select asset_type, count(*) as assets, count(distinct _id) as ids,
          countif(ifnull(author, '') = '') as no_author, countif(likes is null) as no_likes,
          countif(downloads is null) as no_downloads,
          countif(downloads > 0) as with_a_download
        from {EVERY}
        group by asset_type
    """)
    grain
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## H1: history

    The history holds ten dates. Assets removed since an earlier copy are in it,
    but not in the latest catalog.
    The same query shows downloads jumping with almost no likes (F1).
    """)
    return


@app.cell
def _(run_query):
    history_by_date = run_query("""
        select catalog_date, countif(asset_type = 'model') as models,
          countif(asset_type = 'dataset') as datasets, countif(asset_type = 'space') as spaces
        from src__engagement_history
        group by catalog_date
        order by catalog_date
    """)
    history_by_date
    return


@app.cell
def _(run_query):
    last_quarter = run_query("""
        with earlier as (
          select asset_type, _id, downloads_all_time, likes from src__engagement_history
          where catalog_date = '2026-10-01'
        ),
        latest as (
          select asset_type, _id, downloads_all_time, likes from src__engagement_history
          where catalog_date = '2027-01-01'
        )
        select asset_type, countif(latest._id is null) as removed,
          countif(earlier._id is null) as added,
          countif(latest.downloads_all_time - earlier.downloads_all_time >= 10000
            and latest.likes <= 1)
            as gained_10k_downloads_with_1_like_at_most
        from earlier
        full join latest using (asset_type, _id)
        group by asset_type
    """)
    last_quarter
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## A1: what counts as active

    Each row is one possible definition, with the share of all likes and downloads it keeps.
    """)
    return


@app.cell
def _(run_query, EVERY):
    definitions = run_query(f"""
        with x as (
          select asset_type, likes, downloads,
            [
              struct('1 likes>=1 or downloads>=1000' as definition,
                likes >= 1 or ifnull(downloads, 0) >= 1000 as keep),
              ('2 same, and changed in the last 12 months',
                (likes >= 1 or ifnull(downloads, 0) >= 1000) and last_modified >= '2026-01-01'),
              ('3 likes>=2 or downloads>=1000', likes >= 2 or ifnull(downloads, 0) >= 1000),
              ('4 likes>=5 or downloads>=1000', likes >= 5 or ifnull(downloads, 0) >= 1000),
              ('5 downloads>=1 or likes>=1', likes >= 1 or ifnull(downloads, 0) >= 1)
            ] as definitions,
            sum(likes) over () as all_likes, sum(downloads) over () as all_downloads
          from {EVERY}
        )
        select definition, count(*) as assets, countif(asset_type = 'model') as models,
          countif(asset_type = 'dataset') as datasets, countif(asset_type = 'space') as spaces,
          round(sum(likes) / max(all_likes), 3) as share_of_likes,
          round(sum(downloads) / max(all_downloads), 3) as share_of_downloads
        from x, unnest(definitions)
        where keep
        group by definition
        order by definition
    """)
    definitions
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## F1: signs of inflated usage

    Unique users aren't in the source. What is: downloads
    with almost no likes, and how much one publisher holds.
    """)
    return


@app.cell
def _(run_query, EVERY):
    quiet_downloads = run_query(f"""
        select asset_type, countif(downloads >= 10000) as with_10k_downloads,
          countif(downloads >= 10000 and likes <= 1) as of_which_1_like_at_most,
          round(sum(if(downloads >= 10000 and likes <= 1, downloads, 0)) / sum(downloads), 3)
            as their_share_of_downloads
        from {EVERY}
        where asset_type != 'space'
        group by asset_type
    """)
    quiet_downloads
    return


@app.cell
def _(run_query, EVERY):
    publishers = run_query(f"""
        with by_publisher as (
          select asset_type, author, sum(downloads) as downloads from {EVERY}
          where asset_type != 'space'
          group by asset_type, author
        ),
        ranked as (
          select *, sum(downloads) over (partition by asset_type) as total,
            row_number() over (partition by asset_type order by downloads desc) as place
          from by_publisher
        )
        select asset_type, round(sum(if(place = 1, downloads, 0)) / max(total), 3) as top_publisher,
          round(sum(if(place <= 10, downloads, 0)) / max(total), 3) as top_10_publishers
        from ranked
        group by asset_type
    """)
    publishers
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## E1: comparing engagement across types

    Spaces have no downloads, so likes are the only number all three have. Models and datasets
    can also be counted by the Spaces that use them.
    """)
    return


@app.cell
def _(run_query):
    space_uses = run_query("""
        with catalog as (
          select 'model' as asset_type, id as asset_id from src__models group by id
          union all
          select 'dataset', id from src__datasets group by id
        )
        select asset_type, count(*) as links,
          countif(catalog.asset_id is null) as to_assets_not_in_the_catalog,
          count(distinct asset_id) as assets_used
        from src__space_links
        left join catalog using (asset_type, asset_id)
        group by asset_type
    """)
    space_uses
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## S1: what LangGraph needs

    The text there is to label an asset from, beyond its name and tags,
    for assets with 5 or more likes. hub-stats has each card's metadata, not its text.
    """)
    return


@app.cell
def _(run_query):
    text_to_label_from = run_query("""
        select 'space' as asset_type, count(*) as assets,
          countif(json_value(card_data, '$.title') is not null) as with_title,
          countif(json_value(card_data, '$.short_description') is not null) as with_description,
          countif(tags != '[]') as with_tags
        from src__spaces where likes >= 5
        union all
        select 'dataset', count(*), null, countif(ifnull(description, '') != ''),
          countif(tags != '[]')
        from src__datasets where likes >= 5
        union all
        select 'model', count(*), null, null, countif(tags != '[]')
        from src__models where likes >= 5
    """)
    text_to_label_from
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## S2: how much fits in Supabase

    Average bytes of the name and tags under definition 4. A Postgres row also has its numbers,
    dates, IDs, overhead and indexes, so this file assumes about 500 bytes a row in all: about
    100 MB for definition 4, 160 MB for 3 and 430 MB for 1. It's a rough estimate, not measured in
    Postgres. dlt also keeps a staging copy unless the export empties it.
    """)
    return


@app.cell
def _(run_query):
    text_bytes = run_query("""
        with x as (
          select 'model' as asset_type, likes, downloads,
            byte_length(id) + ifnull(byte_length(tags), 0) as b
          from src__models
          union all
          select 'dataset', likes, downloads, byte_length(id) + ifnull(byte_length(tags), 0)
          from src__datasets
          union all
          select 'space', likes, null, byte_length(id) + ifnull(byte_length(tags), 0)
          from src__spaces
        )
        select asset_type, count(*) as assets, round(avg(b)) as average_bytes,
          round(sum(b) / pow(1024, 2)) as total_mib
        from x
        where likes >= 5 or downloads >= 1000
        group by asset_type
    """)
    text_bytes
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## M1: row minimums

    The catalog is 11 to 14 percent above each minimum. Space links only have to be non-empty.
    See `history_by_date` for how the counts have grown.
    """)
    return


@app.cell
def _(run_query):
    rows_now = run_query("""
        select 'src__models' as source_table, count(*) as row_count, 3000000 as minimum
        from src__models
        union all select 'src__datasets', count(*), 1100000 from src__datasets
        union all select 'src__spaces', count(*), 1400000 from src__spaces
        union all select 'src__space_links', count(*), 1 from src__space_links
    """)
    rows_now
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## D1: models listed twice

    The two rows of each share an `_id` and differ only in trending score.
    """)
    return


@app.cell
def _(run_query):
    listed_twice = run_query("""
        select count(*) as models, countif(versions > 1) as with_different_downloads_or_likes
        from (
          select _id,
            count(distinct format('%d %d %d', downloads, downloads_all_time, likes)) as versions
          from src__models
          group by _id
          having count(*) > 1
        )
    """)
    listed_twice
    return


if __name__ == "__main__":
    app.run()
