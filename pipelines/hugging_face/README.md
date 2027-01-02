---
status: building
---

# hugging_face

## Intent

**Purpose:** collect every public model, dataset and Space (hosted demo app) on Hugging Face, with its engagement, to
find gaps in the market for healthcare AI. It adds a first healthcare label and problem area from each asset's tags.
A separate LangGraph workflow reads the exported files from Cloud Storage and makes the final decision on both.

**Sources:**
- hub-stats, a public copy of the whole Hugging Face catalog: names, tags, dates, downloads and likes, updated daily
- Hugging Face's public API: which models and datasets each Space uses, always current

**Schedule:** none. The owner runs it by hand when fresh numbers are needed

**Business questions:**
- Where are the gaps: which healthcare problem areas, once LangGraph has labeled them, get a lot of engagement but have
  few models, datasets and Spaces?
- How many assets does each area have, and how much are they used?
- Does one publisher or asset make up most of an area's engagement, or do its numbers look inflated?
- How have the number of assets and their engagement changed over time?

## Data ingest

Downloads the latest catalog, adds its numbers to a history, and asks the API what each Space uses.

**Business rules** (apply to every table):
- Load every asset, not only healthcare or active ones
- Reload everything each run, except the history
- Stop, and keep the old data, if models, datasets, Spaces or Space links have more than 10% fewer rows than the table
  they replace

**Limits of the source:**
- Downloads count the last 30 days, and aren't unique users. Spaces have none
- The catalog has each card's metadata, but not its text
- An asset removed since an earlier copy is only in the history
- Copies before April 2025 have no all-time downloads
- The catalog can be a day older than what the API says each Space uses
- Some Spaces use a model or dataset that isn't in the catalog

### src__models
- **Grain:** one row per model in the latest catalog, as the source gives it
- **Upstream:** hub-stats models file
- **Downstream:** mrt__assets
- **Business rules:**
  - Add a `url` column with the link to the model's page
  - On a first run, stop if there are fewer than 3,000,000 (M1)

### src__datasets
- **Grain:** one row per dataset
- **Upstream:** hub-stats datasets file
- **Downstream:** mrt__assets
- **Business rules:**
  - Add a `url` column with the link to the dataset's page
  - On a first run, stop if there are fewer than 1,100,000 (M1)

### src__spaces
- **Grain:** one row per Space
- **Upstream:** hub-stats spaces file
- **Downstream:** mrt__assets
- **Business rules:**
  - Add a `url` column with the link to the Space's page
  - On a first run, stop if there are fewer than 1,400,000 (M1)

### src__space_links
- **Grain:** one row per Space and each model or dataset it uses
- **Upstream:** Hugging Face spaces API
- **Downstream:** mrt__assets
- **Business rules:**
  - On a first run, stop if it's empty (M1)

### src__engagement_history
- **Grain:** one row per asset and catalog date
- **Upstream:** hub-stats models, datasets and spaces files, latest and older copies
- **Downstream:** mrt__asset_history
- **Business rules:**
  - Start with the first copy of each quarter, from October 2024
  - Each run adds the latest copy, and never removes or changes other dates
  - Running twice on the same copy doesn't add it twice
  - Keep only the numbers that change: downloads, all-time downloads, likes and trending score. Leave a number empty if
    that copy doesn't have it
  - Don't save the original files of older copies, because hub-stats still has them

## Data transform

Turns the source tables into one table of the assets people use, and one of how their numbers changed.

**Business rules** (apply to every model):
- Keep only assets with 10 or more likes, or 10,000 or more downloads in the last 30 days, in the latest catalog

### mrt__assets
- **Grain:** one row per included model, dataset and Space
- **Upstream:** src__models, src__datasets, src__spaces, src__space_links
- **Downstream:** mrt__asset_history, assets export
- **Business rules:**
  - Keep one row for a model that the catalog lists twice: the one with the higher trending score
  - Keep likes, downloads, all-time downloads and trending score as separate numbers, with no combined score
  - Count the Spaces that use each model or dataset, including Spaces below the threshold
  - Mark an asset as suspect if it has 10,000 or more downloads in the last 30 days, and 1 like or none
  - Keep a Space's title and short description, a dataset's whole description, and the models a model was built from
  - Add whether any of its tags is about healthcare, and the healthcare problem areas those tags map to (T1)
  - Never leave an asset out because its tags aren't about healthcare

### mrt__asset_history
- **Grain:** one row per included asset and catalog date it appears in
- **Upstream:** src__engagement_history, mrt__assets
- **Downstream:** asset_history export
- **Business rules:**
  - Include the dates when an asset was below the threshold
  - Leave out assets that were removed, or are below the threshold now
  - Keep the same four numbers as `mrt__assets`, empty if that copy doesn't have them

## Data export

Sends both tables to CSV files in Cloud Storage, for the LangGraph workflow to label.

**Business rules** (apply to every export):
- Replace the file each run
- Stop, and keep the last file, if the table is empty

### assets
- **Grain:** one row per included asset
- **Upstream:** mrt__assets
- **Downstream:** a CSV file in the bucket
- **Business rules:**
  - Send the ID, type, name, link, publisher, task, tags, dates, text and base models
  - Send each number, the Spaces using it, the suspect mark, and the healthcare label and problem areas (T1)

### asset_history
- **Grain:** one row per included asset and catalog date
- **Upstream:** mrt__asset_history
- **Downstream:** a CSV file in the bucket
- **Business rules:** none beyond the above

## Open questions

> **⚠️ Two questions still need the owner's answers, T1 and M1.** To finish, run
> `/define-business-rules for hugging_face pipeline` in Claude Code. Don't build the transform or export before then.
> Lines above that end in `(T1)` or `(M1)` can still change. Everything else is settled.

Counts are from the catalog of January 1, 2027.

- **T1. Which tags are about healthcare, and which problem area does each one map to?**
  - **Found:** the owner wants this mapping in the SQL, as a column and not a filter, and may add other fields to it.
    Tags are mostly free text from publishers, not a fixed list: the 9,876 included Spaces have 1,911 different ones,
    and 1,175 of those are used once. Only 1,391 of these Spaces have a tag beyond the platform's own. A rough word
    match finds 24 healthcare Spaces by tag, and 125 by name, title or short description. The tags of the included models
    and datasets aren't checked yet
  - **Suggested:** to be decided, once every included asset's tags are listed
- **M1. What should a first run check, with no earlier table to compare with?**
  - **Found:** the owner chose to compare each run with the last one. The first prd run has no last one, and a partial
    load there would become the baseline
  - **Suggested:** on a first run only, use the fixed minimums the ingest step has today
