---
status: building
---

# hugging_face

## Intent

**Purpose:** collect every public model, dataset and Space (hosted demo app) on Hugging Face, with its engagement, to
find gaps in the market for healthcare AI. A separate LangGraph workflow reads the data from Supabase, then decides which
assets are about healthcare and which problem area each one is in. This pipeline doesn't label anything.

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
- If any table is too short, stop and keep the old data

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
- **Downstream:** to be decided
- **Business rules:**
  - Add a `url` column with the link to the model's page
  - Stop if there are fewer than 3,000,000

### src__datasets
- **Grain:** one row per dataset
- **Upstream:** hub-stats datasets file
- **Downstream:** to be decided
- **Business rules:**
  - Add a `url` column with the link to the dataset's page
  - Stop if there are fewer than 1,100,000

### src__spaces
- **Grain:** one row per Space
- **Upstream:** hub-stats spaces file
- **Downstream:** to be decided
- **Business rules:**
  - Add a `url` column with the link to the Space's page
  - Stop if there are fewer than 1,400,000

### src__space_links
- **Grain:** one row per Space and each model or dataset it uses
- **Upstream:** Hugging Face spaces API
- **Downstream:** to be decided
- **Business rules:**
  - Stop if it's empty

### src__engagement_history
- **Grain:** one row per asset and catalog date
- **Upstream:** hub-stats models, datasets and spaces files, latest and older copies
- **Downstream:** to be decided
- **Business rules:**
  - Start with the first copy of each quarter, from October 2024
  - Each run adds the latest copy, and never removes or changes other dates
  - Running twice on the same copy doesn't add it twice
  - Keep only the numbers that change: downloads, all-time downloads, likes and trending score. Leave a number empty if
    that copy doesn't have it
  - Don't save the original files of older copies, because hub-stats still has them

## Data transform

Turns the source tables into one table of assets, with how much each is used now and before.

**Business rules** (apply to every model):
- Keep every model, dataset and Space, and mark the active ones (A1)

### mrt__assets
- **Grain:** one row per model, dataset and Space in the latest catalog
- **Upstream:** src__models, src__datasets, src__spaces, src__space_links, src__engagement_history
- **Downstream:** assets export
- **Business rules:**
  - Keep one row for a model that the catalog lists twice: the one with the higher trending score (D1)
  - An asset is active if it has 5 or more likes, or 1,000 or more downloads in the last 30 days (A1)
  - Keep likes, downloads, all-time downloads and trending score as separate numbers, with no combined score (E1)
  - Count the Spaces that use each model or dataset. Leave out links to assets that aren't in the catalog
  - Add likes and all-time downloads from the newest history copy at least 3 months older, and at least 12 months
    older. Leave them empty if the copy doesn't have them (H1)
  - Mark downloads as suspect at 10,000 or more with 1 like or none (F1)
  - As a short text, keep a Space's title and short description, and the first 500 characters of a dataset's
    description (S1)

## Data export

Sends the active assets to Supabase, a Postgres database, for the LangGraph workflow to label.

**Business rules** (apply to every export):
- Replace the whole table each run
- Stop, and keep the last export, if there are no active assets
- Fail if the database is over 400 MB, because the free plan ends at 500 MB
- Empty the staging copy after each load, so the table isn't stored twice (S2)

### assets
- **Grain:** one row per active asset
- **Upstream:** mrt__assets
- **Downstream:** the `assets` table in Supabase
- **Business rules:**
  - Send the ID, type, name, link, publisher, task, tags, short text and dates (S1)
  - Send the numbers now and before, the Spaces using it and the suspect mark (H1, E1, F1)

## Open questions

Counts are from the catalog of January 1, 2027. `notebooks/hugging_face/profile.py` has a section for each.

- **H1. What history should LangGraph get?**
  - **Found:** the history has 37.9 million rows, far too many for Supabase. Last quarter 60,645 models, 27,180
    datasets and 15,538 Spaces were removed, so counting only current assets over time misses them. Past tags and
    text aren't kept, and can only be rebuilt while hub-stats keeps its older copies
  - **Suggested:** no history table in Supabase. Give each active asset its likes and all-time downloads from 3 and 12
    months before, keep removed assets in BigQuery only, and record nothing more
- **A1. What counts as active?**
  - **Found:** 99.8% of datasets have at least one download in 30 days, so "downloaded" filters nothing. 1 like or
    1,000 downloads keeps 852,120 assets, about 430 MB. 2 likes or 1,000 downloads keeps 324,636, about 160 MB. 5 likes
    or 1,000 downloads keeps 196,305, about 100 MB, with 86% of likes and 96% of downloads, but only 16,388 of 1.6
    million Spaces. Sizes are rough estimates, without the short text
  - **Suggested:** 5 likes or 1,000 downloads, which leaves room for the short text
- **F1. How should inflated usage be handled?**
  - **Found:** 3,697 of the 7,163 datasets with 10,000 or more downloads have 1 like or none, and they hold 18.5% of all
    dataset downloads. For models it's 2,823 of 12,058, with 3.4%. The top 10 publishers hold 39% of model downloads
  - **Suggested:** drop nothing. Mark those assets as suspect, and send the publisher so LangGraph can measure how much
    one dominates an area
- **E1. How should engagement be compared across types?**
  - **Found:** Spaces have no downloads, so likes are the only number all three types have
  - **Suggested:** send each number separately, with no combined score, and compare areas by likes first
- **S1. What does LangGraph need to label an asset?**
  - **Found:** every asset with 5 or more likes has tags. Of those, 85% of datasets have a description and 38% of
    Spaces have a short one. Models have no text beyond their name, tags and task
  - **Suggested:** send the columns above. LangGraph can open the link for a model it can't place
- **S2. How should the export fit the free plan?**
  - **Found:** dev and prd share one database, and its size counts both. The export keeps a staging copy by default,
    so a 125 MB table would take 500 MB across the two
  - **Suggested:** empty the staging copy after each load, which brings that to 250 MB
- **M1. Are the row minimums right?**
  - **Found:** there are 3,384,503 models, 1,216,303 datasets and 1,591,657 Spaces, 11 to 14% above their minimums.
    Space links only have to be non-empty, so a run that got one page of about 990,000 links would replace them all
  - **Suggested:** keep the three minimums, and require 800,000 Space links
- **D1. What about the 13 models the catalog lists twice?**
  - **Found:** the two rows of each differ only in trending score
  - **Suggested:** keep the raw rows, and one row in the mart, with the higher score
