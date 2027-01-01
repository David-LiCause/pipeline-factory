---
status: building
---

# hugging_face

**Proposed by AI, not approved yet.** The owner hasn't been interviewed. Everything marked with a question number, such
as (H1), follows the suggested answer under Open questions.

## Intent

**Purpose:** see which AI models, datasets and Spaces people use, and how that changes. (Q1)

**Sources:**
- Hugging Face's public API: every model, dataset and Space, changing all the time

**Schedule:** Sundays at 09:17 UTC, not turned on yet (Q1)

**Business questions:** (Q1)
- Which models, datasets and Spaces are used the most?
- Which kinds of task have the most models and datasets, and the most downloads?
- Which kinds of task are growing or shrinking?

**Limits of the source:**
- Download counts are for the last 30 days or all time. Older counts can't be fetched again, so history starts at the
  first prd run
- Spaces have no task and no download counts

## Data ingest

Reads the API's lists of popular repos, and loads one table for each type.

**Business rules** (apply to every table):
- Reload everything each run
- Only load active repos: at least 100 downloads in the last 30 days, or at least 5 likes (H2)
- Stop, and keep the old data, if a list ends before it gets down to those limits

### src__models
- **Grain:** one row per active model
- **Upstream:** Hugging Face models API
- **Downstream:** mrt__repos, mrt__repo_summary
- **Business rules:**
  - Stop, and keep the old data, if there are fewer than 260,000 (H3)

### src__datasets
- **Grain:** one row per active dataset
- **Upstream:** Hugging Face datasets API
- **Downstream:** mrt__repos, mrt__repo_summary
- **Business rules:**
  - Stop, and keep the old data, if there are fewer than 210,000 (H3)

### src__spaces
- **Grain:** one row per active Space, by likes only
- **Upstream:** Hugging Face Spaces API
- **Downstream:** mrt__repos
- **Business rules:**
  - Stop, and keep the old data, if there are fewer than 13,000 (H3)

## Data transform

Puts all three types in one table, counts them by task, and saves those counts each week.

**Business rules** (apply to every model):
- Label models and datasets with no task "No task given" (H4)
- "Downloads" means the last 30 days, unless the name says all time (H7)

### mrt__repos
- **Grain:** one row per active repo
- **Upstream:** src__models, src__datasets, src__spaces
- **Downstream:** none
- **Business rules:**
  - A dataset with several tasks shows the first one it lists (H5)

### mrt__repo_summary
- **Grain:** one row per repo type and task
- **Upstream:** src__models, src__datasets
- **Downstream:** snp__repo_summary, repo_summary export
- **Business rules:**
  - A dataset counts once under each of its tasks, so dataset numbers can't be added up (H5)
  - Leave out Spaces (H6)

### snp__repo_summary
- **Grain:** one row per saved version of a repo type and task
- **Upstream:** mrt__repo_summary
- **Downstream:** none
- **Business rules:**
  - Save a new version when a count changes, which is about every week (H1)

## Data export

Sends the summary to a CSV file. (H9)

**Business rules** (apply to every export):
- Replace the file each run
- Stop, and keep the last file, if the summary is empty or has over 100,000 rows

### repo_summary
- **Grain:** one row per repo type and task
- **Upstream:** mrt__repo_summary
- **Downstream:** a CSV file in the bucket
- **Business rules:** none beyond the above

## Open questions

The code already follows each suggestion. H1 is the one to settle before the first prd run. Counts are from a full load on
January 1, 2027.

- **Q1. What should this pipeline answer, for whom, and how often?**
  - **Found:** the Intent above is a guess, based on what was built. It was set to run weekly
  - **Suggested:** keep the three questions above and the weekly schedule
- **H1. Should it keep a history? Settle this before the first prd run.**
  - **Found:** each load replaces the last, and download counts only cover the last 30 days, so past counts are lost
  - **Suggested:** yes, for the summary only. It's about 115 rows a week, against 627,000 for every repo
- **H2. What makes a repo "active"?**
  - **Found:** 100 downloads in 30 days or 5 likes. 80% of models (261,216) only qualify on downloads, and 92% of datasets
  - **Suggested:** keep both limits. Repos will drift in and out
- **H3. How many rows are too few?**
  - **Found:** a normal load has 327,000 models, 284,000 datasets and 16,000 Spaces. The old minimums were about half of
    that, so losing 40% of models would have passed
  - **Suggested:** 260,000, 210,000 and 13,000, which is about three quarters
- **H4. What should happen to repos with no task?**
  - **Found:** 47% of models and 53% of datasets have none. For datasets, that's 62% of all downloads
  - **Suggested:** keep them, labeled "No task given"
- **H5. Which task should a dataset with several count under?**
  - **Found:** 27,227 datasets have more than one, 20% of those with a task. Only the first one listed used to count, and
    Hugging Face doesn't explain the order. It nearly halved question-answering: 6,378 datasets instead of 11,171
  - **Suggested:** count it under each one, because a business question is about tasks
- **H6. Should Spaces be in the summary?**
  - **Found:** they have no task or downloads, so all 16,416 were a single row
  - **Suggested:** leave them out, and keep them in `mrt__repos`
- **H7. Which download number should people use?**
  - **Found:** the summary's last-30-days total was in a column just called `downloads`
  - **Suggested:** call it `downloads_30d`, in the CSV file too
- **H8. Are any dropped fields needed?**
  - **Found:** library, gated access and Space type are cleaned, but reach no finished table. Trending score, descriptions
    and other tags aren't used at all
  - **Suggested:** add one only when a business question needs it
- **H9. Who reads the CSV file?**
  - **Found:** it's in a private bucket, and nobody has said they use it
  - **Suggested:** keep it for now, and drop it if nobody does
