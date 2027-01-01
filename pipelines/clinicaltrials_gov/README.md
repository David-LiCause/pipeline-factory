---
status: building
---

# clinicaltrials_gov

**Proposed by AI, not approved yet.** The owner hasn't been interviewed. Everything marked with a question number, such
as (C1), follows the suggested answer under Open questions.

## Intent

**Purpose:** follow clinical trials about sepsis: which ones are open, who runs them, and how their status changes. (Q1)

**Sources:**
- ClinicalTrials.gov's public API: every trial it finds for "sepsis", updated on weekdays

**Schedule:** every day at 13:17 UTC, not turned on yet (Q1)

**Business questions:** (Q1)
- Which sepsis trials are open now, and who sponsors them?
- Which trials were stopped or withdrawn, and why?
- How does a trial's status change over time?

**Limits of the source:**
- Sponsors enter the data, and some stop updating it. 21% of trials have an unknown status
- Only the latest values can be fetched, so history starts at the first prd run

## Data ingest

Reads every page of the API's "sepsis" search, and loads one table plus one for each list inside a trial.

**Business rules** (apply to every table):
- Reload everything each run, so trials that leave the source are removed (C2)
- Load every trial the search finds, also when it's about a related condition (C1)
- Keep reported results as JSON in one column

### src__studies
- **Grain:** one row per trial
- **Upstream:** ClinicalTrials.gov studies API
- **Downstream:** mrt__trials, mrt__trial_conditions, snp__trials
- **Business rules:**
  - Stop, and keep the old data, if there are fewer than 3,500 (C3)

## Data transform

Cleans the trials, adds two flags, lists each trial's conditions, and saves every change.

**Business rules** (apply to every model):
- Keep observational studies, which `study_type` tells apart (C9)
- A date with only a year and month becomes the 1st of that month (C6)

### mrt__trials
- **Grain:** one row per trial
- **Upstream:** src__studies
- **Downstream:** trials export
- **Business rules:**
  - `mentions_sepsis` is true if the title or a condition says "sepsis" or "septic", but not "antiseptic" (C1)
  - `is_open` is true if the trial is planned, recruiting or under way, and the month it's due to finish hasn't ended (C5)
  - Show if an enrollment number is real or an estimate. Don't add the two together (C7)

### mrt__trial_conditions
- **Grain:** one row per trial and condition
- **Upstream:** src__studies
- **Downstream:** none
- **Business rules:**
  - Keep condition names as the sponsor wrote them (C8)

### snp__trials
- **Grain:** one row per saved version of a trial
- **Upstream:** src__studies
- **Downstream:** none
- **Business rules:**
  - Save a new version when a fact about the trial changes, not only its update date (C4)
  - Mark trials that leave the source as deleted (C4)

## Data export

Sends the trials to Supabase, a Postgres database.

**Business rules** (apply to every export):
- Replace the whole table each run (C10)
- Stop, and keep the last export, if there are no trials
- Fail if the database is over 400 MB, because the free plan ends at 500 MB

### trials
- **Grain:** one row per trial
- **Upstream:** mrt__trials
- **Downstream:** the `trials` table in Supabase
- **Business rules:**
  - Leave out the conditions (C11)

## Open questions

The code already follows each suggestion. C4 is the one to settle before the first prd run. Counts are from a full load on
January 1, 2027.

- **Q1. What should this pipeline answer, for whom, and how often?**
  - **Found:** the Intent above is a guess, based on what was built. It was set to run daily
  - **Suggested:** keep the three questions above and the daily schedule
- **C1. Which trials count as sepsis trials?**
  - **Found:** the search also returns related conditions. 891 of 3,913 trials (23%) don't say "sepsis" or "septic" in
    their title or conditions. They're about things like bacteremia (133), candidemia (47) and malaria (17)
  - **Suggested:** keep them, and add `mentions_sepsis` so either group can be used
- **C2. Should each run reload everything?**
  - **Found:** it used to add only trials updated since the last run, so trials that left the source stayed forever. A
    full load takes about 15 seconds
  - **Suggested:** yes. The cost is less practice with merging, which was one reason for building this pipeline
- **C3. How few trials is too few?**
  - **Found:** a normal load has 3,913. There was no minimum, so an empty reply would have passed
  - **Suggested:** 3,500, which is about 90%
- **C4. What should the history record? Settle this before the first prd run.**
  - **Found:** it used to save a version when a trial's update date moved, with dates back to 2005 that looked like
    history but weren't. Nothing marked removed trials
  - **Suggested:** compare the facts themselves, start on launch day, and mark removed trials
- **C5. When is a trial open?**
  - **Found:** 823 trials (21%) have the status UNKNOWN. Of the 739 with an open status, 205 should have finished already
  - **Suggested:** keep the source's status, and add `is_open`, which leaves out both groups. Suspended trials (13) don't
    count as open either
- **C6. How should dates with only a month be handled?**
  - **Found:** 37% of start dates and 39% of completion dates have no day
  - **Suggested:** use the 1st, and add a flag only if a question measures the time between dates
- **C7. Can enrollment be added up?**
  - **Found:** it mixes real numbers (2,263 trials) with estimates (1,555). 115 withdrawn trials have 0
  - **Suggested:** keep both columns, with a warning not to add them together
- **C8. Should conditions be grouped?**
  - **Found:** sponsors type them freely, so there are 2,626 different names. Standard medical terms are loaded too, but
    not used
  - **Suggested:** add a table of the standard terms only if a question groups by condition
- **C9. Do observational studies count as trials?**
  - **Found:** 1,775 of 3,913 are observational
  - **Suggested:** keep them, because `study_type` tells them apart
- **C10. Should Supabase be replaced or updated each run?**
  - **Found:** it used to update changed trials only, so removed ones stayed. The table is about 2 MB
  - **Suggested:** replace it, because every run reloads everything (C2)
- **C11. Does Supabase need the conditions too?**
  - **Found:** only the trials were sent, and nobody has said what reads them
  - **Suggested:** only if whatever reads it needs them
