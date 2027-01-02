import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import json
    import re
    import sys

    import marimo as mo
    import pandas as pd
    from dotenv import load_dotenv
    from google.cloud import bigquery

    # Lets the notebook import the repo's code, wherever marimo was started from.
    ROOT = next(p for p in mo.notebook_dir().parents if (p / "pyproject.toml").exists())
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    from shared.clients.google import google_credentials
    from shared.settings import REGION, Run, setting

    load_dotenv(ROOT / ".env")
    return REGION, Run, bigquery, google_credentials, json, mo, pd, re, setting


@app.cell
def _(Run, mo):
    # The folder name is the project area, which is also the pipeline name.
    AREA = mo.notebook_dir().name
    DATASET = Run(AREA, env="dev").dataset
    return (DATASET,)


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


@app.cell
def _(EVERY, run_query):
    grain = run_query(f"""
        select asset_type, count(*) as assets, count(distinct _id) as ids,
          countif(ifnull(author, '') = '') as no_author, countif(likes is null) as no_likes,
          countif(downloads is null) as no_downloads,
          countif(downloads > 0) as with_a_download
        from {EVERY}
        group by asset_type
    """)
    grain


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## H1: history

    The history holds ten dates. Assets removed since an earlier copy are in it,
    but not in the latest catalog.
    The same query shows downloads jumping with almost no likes (F1).
    """)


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


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## A1: what counts as active

    Each row is one possible definition, with the share of all likes and downloads it keeps.
    """)


@app.cell
def _(EVERY, run_query):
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


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## F1: signs of inflated usage

    Unique users aren't in the source. What is: downloads
    with almost no likes, and how much one publisher holds.
    """)


@app.cell
def _(EVERY, run_query):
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


@app.cell
def _(EVERY, run_query):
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


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## E1: comparing engagement across types

    Spaces have no downloads, so likes are the only number all three have. Models and datasets
    can also be counted by the Spaces that use them.
    """)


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


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## S1: what LangGraph needs

    The text there is to label an asset from, beyond its name and tags,
    for assets with 5 or more likes. hub-stats has each card's metadata, not its text.
    """)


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


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## S2: how much fits in Supabase

    Average bytes of the name and tags under definition 4. A Postgres row also has its numbers,
    dates, IDs, overhead and indexes, so this file assumes about 500 bytes a row in all: about
    100 MB for definition 4, 160 MB for 3 and 430 MB for 1. It's a rough estimate, not measured in
    Postgres. dlt also keeps a staging copy unless the export empties it.
    """)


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


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## M1: row minimums

    Decided: no check on a first run. Later runs stop if a table shrinks by more than 10%. The
    minimums below are the ones the ingest step had before that. See `history_by_date` for how the
    counts have grown.
    """)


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


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## D1: models listed twice

    The two rows of each share an `_id` and differ only in trending score.
    """)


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


@app.cell(hide_code=True)
def t1_intro(mo):
    mo.md("""
    ## T1: healthcare tags

    The tags of every included asset: 10 or more likes, or 10,000 or more downloads in the last
    30 days. Loaded once, then counted in memory.
    """)


@app.cell
def t1_included(run_query):
    included = run_query("""
        select 'model' as asset_type, id, likes, downloads, tags, pipeline_tag as task,
          cast(null as string) as text
        from src__models
        where likes >= 10 or downloads >= 10000
        qualify row_number() over (partition by _id order by trending_score desc) = 1
        union all
        select 'dataset', id, likes, downloads, tags, null, description from src__datasets
        where likes >= 10 or downloads >= 10000
        union all
        select 'space', id, likes, null, tags, null,
          concat(ifnull(json_value(card_data, '$.title'), ''), ' ',
            ifnull(json_value(card_data, '$.short_description'), ''))
        from src__spaces
        where likes >= 10
    """)
    included.groupby("asset_type").size()
    return (included,)


@app.cell
def t1_tags(included, json):
    asset_tags = (
        included.assign(tag=included["tags"].fillna("[]").map(json.loads))
        .explode("tag")
        .dropna(subset="tag")
        .assign(tag=lambda d: d["tag"].str.strip().str.lower())
        .drop_duplicates(["asset_type", "id", "tag"])[
            ["asset_type", "id", "likes", "downloads", "tag"]
        ]
    )
    asset_tags.groupby("asset_type")["tag"].agg(["size", "nunique"])
    return (asset_tags,)


@app.cell
def t1_mapping(asset_tags, pd, re):
    # A tag matches if it has one of these as whole words, ignoring case and punctuation.
    USE_CASE_WORDS = {
        "Clinical decision support": (
            "diagnosis|clinical reasoning|medical reasoning|diagnostic reasoning|"
            "clinical decision|usmle|medqa|triage|internal medicine|emergency medicine|"
            "evidence based medicine|care plan"
        ),
        "Imaging and diagnostics": (
            "radiology|radiograph|radiographs|radiography|xray|x ray|mri|fmri|mpmri|"
            "(?<!snomed )ct|cbct|ultrasound|medical imaging|medicalimaging|medical image|"
            "diagnostic imaging|neuroimaging|brain imaging|echocardiography|fundus|mammography|"
            "pathology|histopathology|histopathological|histology|cytopathology|dermatopathology|"
            "dermatology|skin cancer|skin disease|skin condition|ophthalmology|retina|"
            "retinopathy|dental|dentistry|cardiology|cardiac|cardiovascular|ecg|ekg|"
            "electrocardiogram|electrocardiography|eeg|ieeg|tumor segmentation|cancer detection"
        ),
        "Surgery and procedures": "surgery|surgical|endoscopy|radiotherapy|healthcare robotics",
        "Clinical documentation and records": (
            "ehr|electronic health|fhir|icd|snomed|umls|hipaa|clinical nlp|medical nlp|"
            "biomedical nlp|clinical text|clinical notes|medical notes|medical terminology|"
            "disease entity recognition|de identification|deidentification|de identified|"
            "medical asr|clinical asr|medical transcription|clinical documentation|"
            "clinical report generation|radiology report|radiology reports|patient summary|"
            "doctor patient|clinical dialogue|clinical conversation"
        ),
        "Revenue cycle and payers": (
            "medical coding|medical billing|icd|cpt codes|medical claims|insurance claims|"
            "health insurance|prior authorization|medicare|medicaid|revenue cycle|"
            "health economics|health expenditures"
        ),
        "Front office and patient access": (
            "appointment scheduling|patient scheduling|patient intake|patient access|"
            "medical receptionist|patient referral"
        ),
        "Hospital operations": (
            "hospital|hospitals|care management|medical management|patient flow|length of stay"
        ),
        "Patient engagement and virtual care": (
            "mental health|psychiatry|psychotherapy|psychological|depression|counseling|"
            "nutrition|fitness|sleep|wellness|medical chatbot|medical consultation|"
            "patient education|telehealth|telemedicine|remote monitoring|wearable|wearables|"
            "heart rate"
        ),
        "Life sciences R&D": (
            "drug|drugs|pharma|pharmacology|pharmaceutical|pharmacy|pharmacovigilance|"
            "therapeutics|medication|antibody|antibodies|molecule|molecules|molecular property|"
            "toxicology|genomics|genomic|genome|dna|rna|mrna|gene|genes|genetics|protein|"
            "proteins|single cell|scrna|bioinformatics|epigenomics|metagenomics|molecular biology"
        ),
        "Clinical trials and research": (
            "clinical trial|clinical trials|clinicaltrials|clinical research|pubmed|"
            "biomedical research|medical literature|real world evidence"
        ),
        "Public and population health": (
            "public health|population health|epidemiology|covid|covid19|infectious disease|"
            "vaccine|rural health|social determinants"
        ),
    }
    # These say an asset is about healthcare, but not what it's used for.
    GENERAL_WORDS = (
        "medical|medicine|healthcare|health|heathcare|clinical|biomedical|biomed|biomedicine|"
        "doctor|patient|patients|nursing|disease|diseases|cancer|cancers|oncology|tumor|tumors|"
        "tumour|neurology|neuroscience|stroke|alzheimer|alzheimers|dementia"
    )
    # Tags with these words are about something else, such as editing a model or farming.
    NOT_HEALTH_WORDS = (
        "model mri|model xray|mri guided|model surgery|layer surgery|weight surgery|"
        "tokenizer surgery|bug triage|vulnerability triage|fault diagnosis|trajectory diagnosis|"
        "protein fitness|plant|crop|leaf|structural health"
    )

    def _matches(words):
        pattern = re.compile(f" (?:{words}) ")
        other = re.compile(f" (?:{NOT_HEALTH_WORDS}) ")
        return {
            tag for tag, text in _texts.items() if pattern.search(text) and not other.search(text)
        }

    _texts = {
        tag: " " + re.sub(r"[^a-z0-9]+", " ", tag).strip() + " "
        for tag in asset_tags["tag"].unique()
        if ":" not in tag
    }
    healthcare_tags = pd.DataFrame(
        [
            (use_case, tag)
            for use_case, words in {**USE_CASE_WORDS, "(general)": GENERAL_WORDS}.items()
            for tag in _matches(words)
        ],
        columns=["use_case", "tag"],
    )
    healthcare_assets = asset_tags.merge(healthcare_tags, on="tag")
    return healthcare_assets, healthcare_tags


@app.cell
def t1_use_case_counts(healthcare_assets):
    use_case_counts = (
        healthcare_assets.drop_duplicates(["use_case", "asset_type", "id"])
        .pivot_table(
            index="use_case", columns="asset_type", values="id", aggfunc="count", fill_value=0
        )
        .assign(assets=lambda d: d.sum(axis=1))
        .join(
            healthcare_assets.drop_duplicates(["use_case", "asset_type", "id"])
            .groupby("use_case")[["likes", "downloads"]]
            .sum()
        )
        .join(
            healthcare_assets.groupby(["use_case", "tag"])
            .size()
            .sort_values(ascending=False)
            .reset_index()
            .groupby("use_case")["tag"]
            .agg(lambda tags: ", ".join(tags.head(6)))
            .rename("most_used_tags")
        )
        .sort_values("assets", ascending=False)
    )
    use_case_counts


@app.cell
def t1_tag_crosswalk(asset_tags, healthcare_tags):
    # What mrt__tag_crosswalk would look like. The platform's own tags,
    # such as license:mit, are left out.
    tag_crosswalk = (
        asset_tags[~asset_tags["tag"].str.contains(":")]
        .groupby("tag")
        .agg(assets=("id", "size"))
        .reset_index()
        .merge(healthcare_tags, on="tag", how="left")
        .assign(is_healthcare=lambda d: d["use_case"].notna())
        .replace({"use_case": {"(general)": None}})
    )
    # A tag with a use case doesn't need its row without one.
    tag_crosswalk = tag_crosswalk[
        tag_crosswalk["use_case"].notna()
        | ~tag_crosswalk["tag"].isin(tag_crosswalk.dropna(subset="use_case")["tag"])
    ].sort_values(["is_healthcare", "assets"], ascending=False)
    tag_crosswalk


@app.cell(hide_code=True)
def example_intro(mo):
    mo.md("""
    ## Example rows

    What `mrt__assets` would look like under the README's rules, for a few odd cases.
    """)


@app.cell
def example_numbers(run_query):
    _ids = ", ".join(
        f"'{i}'"
        for i in [
            "google/medgemma-4b-it",
            "BioMistral/BioMistral-7B",
            "MahmoodLab/UNI2-h",
            "genzeonplatform/healthcare-brain-diagnosis-icd-ner",
            "actava/chi-bench",
            "Amod/mental_health_counseling_conversations",
            "google/cellgemma-e4b",
            "microsoft/phi-4",
        ]
    )
    asset_numbers = run_query(f"""
        with uses as (
          select asset_type, asset_id, count(distinct space_id) as spaces_using_it
          from src__space_links group by 1, 2
        ),
        x as (
          select 'model' as asset_type, id, likes, downloads, downloads_all_time, trending_score,
            base_models
          from src__models
          qualify row_number() over (partition by _id order by trending_score desc) = 1
          union all
          select 'dataset', id, likes, downloads, downloads_all_time, trending_score, null
          from src__datasets
          union all
          select 'space', id, likes, null, null, trending_score, null from src__spaces
        ),
        picked as (
          (select * from x where id in ({_ids}))
          union distinct
          (select * from x where likes <= 1 and downloads >= 10000 and id like 'OpenMed/%'
           order by downloads desc limit 1)
          union distinct
          (select * from x where asset_type = 'space' order by likes desc limit 1)
        )
        select picked.*, ifnull(spaces_using_it, 0) as spaces_using_it,
          ifnull(downloads, 0) >= 10000 and likes <= 1 as is_suspect
        from picked left join uses on uses.asset_type = picked.asset_type and asset_id = picked.id
    """)
    asset_numbers
    return (asset_numbers,)


@app.cell
def example_rows(asset_numbers, healthcare_assets):
    _labels = (
        healthcare_assets.groupby(["asset_type", "id"])["use_case"]
        .agg(lambda u: ", ".join(sorted(set(u) - {"(general)"})))
        .rename("use_cases")
        .reset_index()
        .assign(is_healthcare=True)
    )
    example_rows = asset_numbers.merge(_labels, on=["asset_type", "id"], how="left").assign(
        is_healthcare=lambda d: d["is_healthcare"].eq(True),
        use_cases=lambda d: d["use_cases"].fillna(""),
    )
    example_rows


if __name__ == "__main__":
    app.run()
