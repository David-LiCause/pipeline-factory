# Pipelines

A **pipeline** is the whole process for one data source: ingest, transform and, for some, export. Say "pipeline", not
"workflow".

## Who owns what

| | What | How it's reviewed |
| --- | --- | --- |
| **Owner** | The pipeline's `README.md`: its intent and business rules | Read and approved |
| | Cost per run, and test coverage | Shown in each pull request |
| **AI** | All the code: ingest, transform, export and tests | By checks, not by reading it |

Data checks aren't reviewed separately, because the business rules cover them.

## Folders

Almost every change to a pipeline stays in its own folder:

```
pipelines/<pipeline>/
  README.md                 what it's for and how it should behave
  __init__.py
  ingest/                   dlt: __init__.py exposes run, pipeline.py has the code
  transform/                its dbt project
    dbt_project.yml  packages.yml  package-lock.yml
    macros/generate_schema_name.sql
    models/{stg,int,mrt}/   int only if needed
    snapshots/              only if it keeps history
    tests/                  only for data tests that are one SQL query
  export/                   dlt, only if it has one. Same files as ingest
  tests/                    test_ingest.py and test_export.py
```

- **Nothing else goes in the folder.** A step that doesn't exist yet has no folder.
- **Shared code is in `shared/`,** outside `pipelines/`, so it's clear when a change affects every pipeline.
- **Schedules are in `.github/workflows/schedule-<pipeline>.yml`,** because GitHub requires it.
- **Notebooks are in `notebooks/<pipeline>/`.**

## README

It defines the intent and the judgment calls in plain language, and the code is built from it. Include something only if
a different answer would change the output. Start from the template, which `--add readme` creates. This example is made
up:

```
---
status: built
---

# coverage_policies

## Intent

**Purpose:** look up what Medicare covers.

**Sources:**
- CMS coverage database: national coverage policies, updated weekly

**Schedule:** Mondays at 12:17 UTC

**Business questions:**
- Which treatments does Medicare cover?

## Data ingest

Downloads the policy file and loads its table.

**Business rules** (apply to every table):
- Reload everything each run

**Limits of the source:**
- It only has each policy's latest version

### src__policies
- **Grain:** one row per policy version
- **Upstream:** CMS policy file
- **Downstream:** mrt__policies
- **Business rules:** none beyond the above

## Data transform

Turns the policy file into one clean table.

**Business rules** (apply to every model):
- Leave out retired policies

### mrt__policies
- **Grain:** one row per policy, latest version only
- **Upstream:** src__policies
- **Downstream:** policy_list export
- **Business rules:**
  - "Active" means it has a start date and no end date

## Data export

Sends the policies to a CSV file.

**Business rules** (apply to every export):
- Replace the file each run

### policy_list
- **Grain:** one row per policy
- **Upstream:** mrt__policies
- **Downstream:** a CSV file in the bucket
- **Business rules:** none beyond the above
```

The conformance tests read this file, so keep the headings, labels and order exactly as above.

**Parts**
- **Status:** `building` while the README is ahead of the code, and `built` once they match. The last build pull request
  sets `built`. One that changes a business rule sets it back to `building`.
- **Schedule:** the time in UTC. Say so if it isn't turned on yet.
- **Limits of the source** is the one optional part: what readers need to know that isn't a rule. `profile-data` adds it
  after exploring the data, because nobody knows the limits before that. It's always a list.
- **Business rules** for a whole step are always a list. For one entry, write "none beyond the above" if there are none.
- **No export:** write "None." under Data export, and nothing else.

**Entries**
- **Ingest** has one for each `src__` table. Lists inside a table, such as `src__studies__conditions`, belong to their
  table's entry.
- **Transform** has one for each `mrt__` and `snp__` table, or for each group of `mrt__` tables. A group such as
  `### mrt__eligibility` covers every `mrt__eligibility__*` table, and its Grain names each one. A snapshot can't be
  rebuilt, so the owner approves it like a mart.
- **`stg` and `int` models belong to AI,** so they aren't listed. A judgment call in one goes under the `mrt__` table it
  affects.
- **Export** has one for each file or table it sends, named after it.

**Upstream and Downstream** are names separated by commas, or "none". They're approved before the code exists. Once the
status is `built`, they have to match dbt:
- List the nearest `src__`, `mrt__` or `snp__` tables, skipping `stg` and `int`.
- Write an export in a mart's Downstream as its entry's name, then "export": `policy_list export`.
- While building, Downstream can say "to be decided".

**Drafts**
- **`## Open questions`** is a temporary last section. [`process.md`](process.md#open-questions) has its format. A line
  that depends on a question ends with its ID, such as `(T1)`. The interview removes the marks along with the questions.
- **If AI drafted the README without the owner,** a paragraph starting "**Proposed by AI, not approved yet.**" goes under
  the title. Never write an answer as if the owner gave it.

Aim for about 500 words without the open questions. Tables with a lot of lineage run a little longer.
