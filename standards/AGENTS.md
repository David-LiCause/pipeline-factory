# Standards

How pipelines are built here. Everything in this folder needs the owner's approval to change, so never loosen a
standard or a test to make a pull request pass.

| File | Read it when you |
| --- | --- |
| [`docs/pipeline.md`](docs/pipeline.md) | add a file to a pipeline, or write its README |
| [`docs/names.md`](docs/names.md) | name a pipeline, table, file or dataset |
| [`docs/defaults.md`](docs/defaults.md) | need to know what to do when the README doesn't say |
| [`docs/ingest.md`](docs/ingest.md) | load data from a source |
| [`docs/transform.md`](docs/transform.md) | write dbt models |
| [`docs/export.md`](docs/export.md) | send a finished table somewhere else |
| [`docs/testing.md`](docs/testing.md) | test a change, run it in dev, or measure it |
| [`docs/process.md`](docs/process.md) | start or change a pipeline, open a pull request or ticket, work unattended, or change a protected file |

**`templates/`** has the starting files for a new pipeline. Add only the part you're working on:

```sh
uv run python standards/templates/new_pipeline.py <name> --add <readme|ingest|transform|export|schedule>
```

It never overwrites a file, and marks every gap to fill in with `TODO`.

**`conformance-tests/`** checks that every pipeline follows these standards. Run them with `make conformance-tests`.
`helpers.py` lists the pipelines that haven't moved to this structure yet, in `NOT_MOVED`. They aren't checked.
