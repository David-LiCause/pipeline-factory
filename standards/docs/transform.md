# Transform

Turns `src__` tables into `mrt__` tables with dbt. Start with `--add transform`.
[`cms_medicare_ncd`](../../pipelines/cms_medicare_ncd/transform) is the example to copy from.
Write models in SQL, the default. Python models aren't set up yet: see [the plan](../../docs/python-models.md).

## One project per pipeline

Each pipeline has its own dbt project, so a broken one can't block the others. They share one local package, `shared`, in
`shared/transform/`.

- **Use shared code** with its package name, such as `{{ shared.partial_date('start_date') }}`. `dbt_utils` comes with it.
- **Move code to `shared/transform/`** once a second pipeline needs it.
- **Put data tests any pipeline can use in `shared/transform/tests/generic/`,** and name the package to use one:
  `shared.not_blank`.
- **Every project needs its own `generate_schema_name`,** because dbt ignores the one in a package. It names the dataset
  and blocks writing to prd from a laptop.
- **One project can't `ref()` another's models.** To combine pipelines, a new one reads their `mrt__` tables as sources.
- **Run it with `make`,** never `dbt` directly, or dev tables won't expire.

## Look at the data first

Check each source table before writing rules or models for it:

- **Grain:** is the key unique, and never empty?
- **Empty values:** how many in each column you'd use? Blanks, zeros and placeholder dates count too.
- **Duplicates:** the same thing under two keys?
- **Odd values:** unknown codes, impossible dates, text in number columns, totals that don't add up.
- **Joins:** how many rows find no match, and how many find several? Row counts shouldn't change by accident.
- **Coverage:** do the dates and rows cover what the business questions ask about?
- **Two records of one fact:** do they agree? CMS marks retired policies in the title and with a date, and they differ.
- **History:** does the source keep old versions, or replace them?

Read the source's own data dictionary. It often settles a question before it has to be asked.

## Layers

| Layer | What it does | Built as |
| --- | --- | --- |
| `stg` | One model for each source table it uses. Renames, sets types, turns blanks into null. No joins | View |
| `int` | Steps shared by several marts. Only if needed | View |
| `mrt` | What people and exports read. Joins, and applies the business rules | Table |
| `snp` | Every version of a row, if the README asks for history | Snapshot |

Describe every `mrt__` model, and any column a reader could misunderstand.

## Tests

- **Every model has a key,** tested as `unique` and `not_null`. For a key of several columns, use
  `dbt_utils.unique_combination_of_columns`, and `not_null` on each. A test with `where` or `severity: warn` doesn't count.
- **Test what the README promises:** `relationships`, `accepted_values` and your own tests. `accepted_values` ignores
  nulls, so add `not_null` too.
- **Put a test that must stop the run on `stg`.** dbt runs a mart's tests after replacing it, so a test there is too late.
- **Write a unit test for logic that's easy to get wrong,** such as picking the latest version or a rule with several
  conditions. Skip it for plain renames. Unit tests need BigQuery, so they run with dev runs, not in `make unit-tests`.
- **Source freshness:** add a check if old data means something is wrong. If the source is often unchanged, say so
  instead.

## Snapshots

History can't be rebuilt, so the prd table is the only copy.

- **Never drop or rename one, or change its key.**
- **Compare a written list of columns** (`strategy: check`). Leave out timestamps and anything that a code change would
  alter, or every row gets a new version.
- **Never snapshot a column that depends on today's date.** It would save versions that nobody made.
- **Set `hard_deletes`,** so rows that leave the source don't stay "current".
