---
status: built
---

# clinicaltrials_gov

## Intent

**Purpose:** follow clinical trials about sepsis: which ones are open, who runs them, and how their status changes.

**Sources:**
- ClinicalTrials.gov's public API: every trial it finds for "sepsis", updated on weekdays

**Schedule:** every day at 13:17 UTC, not turned on yet

**Business questions:**
- Which sepsis trials are open now, and who sponsors them?
- Which trials were stopped or withdrawn, and why?
- How does a trial's status change over time?

## Data ingest

Reads every page of the API's "sepsis" search, and loads one table plus one for each list inside a trial.

**Business rules** (apply to every table):
- Reload everything each run, so trials that leave the source are removed
- Load every trial the search finds, also when it's about a related condition
- Keep reported results as JSON in one column

**Limits of the source:**
- Sponsors enter the data, and some stop updating it. 21% of trials have an unknown status
- Only the latest values can be fetched, so history starts at the first prd run

### src__studies
- **Grain:** one row per trial
- **Upstream:** ClinicalTrials.gov studies API
- **Downstream:** mrt__trials, mrt__trial_conditions, snp__trials
- **Business rules:**
  - Stop, and keep the old data, if there are fewer than 3,500

## Data transform

Cleans the trials, adds two flags, lists each trial's conditions, and saves every change.

**Business rules** (apply to every model):
- Keep observational studies, which `study_type` tells apart
- A date with only a year and month becomes the 1st of that month

### mrt__trials
- **Grain:** one row per trial
- **Upstream:** src__studies
- **Downstream:** trials export
- **Business rules:**
  - `mentions_sepsis` is true if the title or a condition says "sepsis" or "septic", but not "antiseptic"
  - `is_open` is true if the trial is planned, recruiting or under way, and the month it's due to finish hasn't ended
  - Keep the source's status as it is. Trials with an unknown status, and suspended ones, don't count as open
  - Show if an enrollment number is real or an estimate. Don't add the two together

### mrt__trial_conditions
- **Grain:** one row per trial and condition
- **Upstream:** src__studies
- **Downstream:** none
- **Business rules:**
  - Keep condition names as the sponsor wrote them

### snp__trials
- **Grain:** one row per saved version of a trial
- **Upstream:** src__studies
- **Downstream:** none
- **Business rules:**
  - Save a new version when a fact about the trial changes, not only its update date
  - Mark trials that leave the source as deleted

## Data export

Sends the trials to Supabase, a Postgres database.

**Business rules** (apply to every export):
- Replace the whole table each run
- Stop, and keep the last export, if there are no trials
- Fail if the database is over 400 MB, because the free plan ends at 500 MB

### trials
- **Grain:** one row per trial
- **Upstream:** mrt__trials
- **Downstream:** the `trials` table in Supabase
- **Business rules:**
  - Leave out the conditions
