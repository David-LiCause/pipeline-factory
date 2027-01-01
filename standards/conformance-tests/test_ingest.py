"""Every ingest step has the same way in and the same runner. See standards/docs/ingest.md."""

import importlib
import inspect

import helpers
import pytest

every_ingest = pytest.mark.parametrize("name", helpers.pipelines("ingest"))


@every_ingest
def test_it_has_the_standard_way_in(name):
    module = importlib.import_module(f"pipelines.{name}.ingest")
    assert list(inspect.signature(module.run).parameters) == ["run"]


@every_ingest
def test_it_uses_the_shared_runner(name):
    assert "shared.ingest.runner" in helpers.imports(name, "ingest")
    calls = helpers.calls(name, "ingest")
    assert "dlt.pipeline" not in [call for call, _ in calls], "Use runner.build_pipeline() instead"
    loads = [options for call, options in calls if call == "runner.load"]
    assert loads, "Load with runner.load()"
    assert all(options.get("min_rows") == "MIN_ROWS" for options in loads), (
        "Pass min_rows=MIN_ROWS to runner.load()"
    )


@every_ingest
def test_every_source_table_has_a_minimum_row_count(name):
    module = importlib.import_module(f"pipelines.{name}.ingest.pipeline")
    assert module.MIN_ROWS.keys() == helpers.readme(name).tables("Data ingest").keys(), (
        "MIN_ROWS needs one entry for each src__ table in the README"
    )


@every_ingest
def test_it_has_tests(name):
    assert helpers.test_count(name, "tests/test_ingest.py"), "Add tests to tests/test_ingest.py"
