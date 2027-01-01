# Defaults

These apply to every pipeline. A README only mentions one when the pipeline does something different.

| Topic | Default |
| --- | --- |
| **Loading** | Reload everything each run. Load only changes when a full reload is too slow or costly |
| **Empty or short loads** | Fail before replacing anything if a table is empty or below a set minimum |
| **History** | Keep only the latest data. Each README says so, or asks for a snapshot |
| **Duplicates** | Every model has a key tested as unique and not null, and a duplicate fails the run. Removing duplicates is a business rule, never silent |
| **Missing values** | Blanks become null in `stg`. Keep the row, don't fill in a value, and keep rows that don't match in a join. Labels such as "Unknown" are a business rule |
| **Schema changes** | New tables and columns are accepted. A changed column type fails the load |
| **Raw files** | Save the original for downloaded files. Don't for APIs |
| **File retention** | 180 days for everything in the bucket. Changing it needs Terraform |
| **Snapshot prefix** | `snp__`, such as `snp__trials` |
| **Dev run before merging** | Required when a change touches a pipeline's ingest, transform or export, or `shared/`. Run twice if the loading logic changed |
| **Materialization** | `stg` and `int` are views, `mrt` are tables. Incremental only when rebuilding is too slow or costly |

- **Ask about history for every pipeline before its first prd run,** because history that wasn't kept can't be rebuilt.
- **Why type changes fail:** with dlt's own default, text arriving in a number column goes to a new `<column>__v_text`
  column, and the original is left empty with no error.
