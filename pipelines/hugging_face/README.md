---
status: building
---

# hugging_face

## Intent

**Purpose:** collect every public model, dataset and Space (hosted demo app) on Hugging Face, with its engagement, to
understand the market landscape for healthcare AI. It adds a first healthcare label and use cases from each asset's tags.
A separate LangGraph workflow reads the exported files from Cloud Storage and makes the final decision on both, with the
same list of use cases.

**Sources:**
- hub-stats, a public copy of the whole Hugging Face catalog: names, tags, dates, downloads and likes, updated daily
- Hugging Face's public API: which models and datasets each Space uses, always current

**Schedule:** none. The owner runs it by hand when fresh numbers are needed

**Business questions:**
- Which healthcare use cases, once LangGraph has labeled them, get a lot of engagement but have few models, datasets and
  Spaces?
- How many assets does each use case have, and how much are they used?
- Does one publisher or asset make up most of a use case's engagement, or do its numbers look inflated?
- How have the number of assets and their engagement changed over time?

## Data ingest

Downloads the latest catalog, adds its numbers to a history, and asks the API what each Space uses.

**Business rules** (apply to every table):
- Load every asset, not only healthcare or active ones
- Reload everything each run, except the history
- Stop, and keep the old data, if models, datasets, Spaces or Space links have more than 10% fewer rows than the table
  they replace
- A first run has nothing to compare with, so it loads whatever is available, with no check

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
- **Downstream:** mrt__tag_crosswalk, mrt__assets
- **Business rules:**
  - Add a `url` column with the link to the model's page

### src__datasets
- **Grain:** one row per dataset
- **Upstream:** hub-stats datasets file
- **Downstream:** mrt__tag_crosswalk, mrt__assets
- **Business rules:**
  - Add a `url` column with the link to the dataset's page

### src__spaces
- **Grain:** one row per Space
- **Upstream:** hub-stats spaces file
- **Downstream:** mrt__tag_crosswalk, mrt__assets
- **Business rules:**
  - Add a `url` column with the link to the Space's page

### src__space_links
- **Grain:** one row per Space and each model or dataset it uses
- **Upstream:** Hugging Face spaces API
- **Downstream:** mrt__assets
- **Business rules:** none beyond the above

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

Turns the source tables into one table of the assets people use, one of how their numbers changed, and one that maps their
tags to healthcare use cases.

**Business rules** (apply to every model):
- Keep only assets with 10 or more likes, or 10,000 or more downloads in the last 30 days, in the latest catalog

### mrt__tag_crosswalk
- **Grain:** one row per tag and use case, or one row for a tag with no use case
- **Upstream:** src__models, src__datasets, src__spaces
- **Downstream:** mrt__assets
- **Business rules:**
  - List every tag that an included asset has, healthcare or not, except the platform's own, such as `license:mit`
  - Show whether the tag is about healthcare, its use case, and how many included assets have it
  - The use cases are: Clinical decision support, Imaging and diagnostics, Surgery and procedures, Clinical documentation
    and records, Revenue cycle and payers, Front office and patient access, Hospital operations, Patient engagement and
    virtual care, Life sciences R&D, Clinical trials and research, and Public and population health
  - A tag fits a use case if it has one of that use case's words. The words are listed in the SQL
  - Match whole words only, ignoring case and punctuation: `chest-x-ray` matches "x ray", but `instruct` doesn't match "ct"
  - Listed exceptions that mean something else, such as `plant-disease`, aren't about healthcare
  - A general tag, such as `medical`, is about healthcare but has no use case

### mrt__assets
- **Grain:** one row per included model, dataset and Space
- **Upstream:** src__models, src__datasets, src__spaces, src__space_links, mrt__tag_crosswalk
- **Downstream:** mrt__asset_history, assets export
- **Business rules:**
  - Keep one row for a model that the catalog lists twice: the one with the higher trending score
  - Keep likes, downloads, all-time downloads and trending score as separate numbers, with no combined score
  - Count the Spaces that use each model or dataset, including Spaces below the threshold
  - Mark an asset as suspect if it has 10,000 or more downloads in the last 30 days, and 1 like or none
  - Keep a Space's title and short description, a dataset's whole description, and the models a model was built from
  - Add whether any of its tags is about healthcare, and every use case those tags map to, from `mrt__tag_crosswalk`
  - If its tags are about healthcare but fit no use case, label it healthcare and leave the use case empty
  - The healthcare label and use cases are only extra columns. Never leave an asset out because of its tags

### mrt__asset_history
- **Grain:** one row per included asset and catalog date it appears in
- **Upstream:** src__engagement_history, mrt__assets
- **Downstream:** asset_history export
- **Business rules:**
  - Include the dates when an asset was below the threshold
  - Leave out assets that were removed, or are below the threshold now
  - Keep the same four numbers as `mrt__assets`, empty if that copy doesn't have them

## Data export

Sends the assets and their history to CSV files in Cloud Storage, for the LangGraph workflow to label.

**Business rules** (apply to every export):
- Replace the file each run
- Stop, and keep the last file, if the table is empty

### assets
- **Grain:** one row per included asset
- **Upstream:** mrt__assets
- **Downstream:** a CSV file in the bucket
- **Business rules:**
  - Send the ID, type, name, link, publisher, task, tags, dates, text and base models
  - Send each number, the Spaces using it, the suspect mark, and the healthcare label and use cases

### asset_history
- **Grain:** one row per included asset and catalog date
- **Upstream:** mrt__asset_history
- **Downstream:** a CSV file in the bucket
- **Business rules:** none beyond the above
