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
