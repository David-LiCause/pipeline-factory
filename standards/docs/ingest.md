# Ingest

Loads a source into `src__` tables with dlt. Start with `--add ingest`.
[`cms_medicare_ncd`](../../pipelines/cms_medicare_ncd/ingest/pipeline.py) is the example to copy from.

## What every load has

- **`run(run)`** in `ingest/__init__.py`, which `shared.run` calls.
- **`NAME`**, the pipeline's name.
- **`MIN_ROWS`**, with one entry for each `src__` table in the README. Pass it to `runner.load(..., min_rows=MIN_ROWS)`.
  The load stops before replacing anything if a table gets fewer rows. Use 1 for "not empty", a higher number if the
  README gives one, and 0 for a table that only loads changes.
- **`runner.build_pipeline()` and `runner.load()`.** Never call `dlt.pipeline()` yourself: the runner sets the names,
  adds `src__`, and stops on a changed column type.

## How to write it

- **Keep it thin.** dlt already handles requests, retries, paging, incremental loads, schema changes and writing to each
  destination. Don't rebuild those.
- **Load what the source gives.** Cleaning, renaming and types belong in `stg` models. If a value could be misread, such
  as "20.10" turning into 20.1, load the column as text.
- **Set `via_gcs=True`** to load through the bucket. Replacing a table in one step depends on it.
- **Download files with `downloads.save()`, and unpack ZIPs with `downloads.unzip()`.** Both stop at 5 GiB, before they
  fill the machine. To allow more, pass a larger `max_bytes`.
- **Save the original file** with `raw_files.save_raw()` if the source is a download. Don't for APIs.
- **Don't trust a file's date** to tell whether the data changed. Compare the data itself.
- **Make reruns safe.** A second run must not add duplicates.
- **Warnings start with "Warning:"** and don't stop the load. The README says what's only worth a warning.
- **A login** comes from `setting("<NAME>")`. Add the empty name to `.env.example`, and never print it.

## What goes in `shared/`

| In `shared/` | In the pipeline |
| --- | --- |
| Names, the block on writing to prd, Google Cloud and Supabase logins | The source's address, paging, fields, keys and quirks |
| The load and export runners, saving raw files, the size limit on downloads | Its `MIN_ROWS`, and any size limit of its own |
| Data checks that more than one pipeline uses, in `shared/checks.py` | Checks that only it uses |

Move code to `shared/` once a second pipeline needs it, in its own pull request.

## Tests

`tests/test_ingest.py` uses made-up data and a local file, through the `local` fixture in `shared/testing.py`. Cover:
- a second run, with and without `full`: no duplicates
- too few rows: the old table stays
- paging and loading only changes, if the source has them
- bad or missing source data
- each ingest rule in the README
