"""Every export has the same way in, and only reads finished marts. See standards/docs/export.md."""

import importlib
import inspect
import re

import helpers
import pytest

every_export = pytest.mark.parametrize("name", helpers.pipelines("export"))


@every_export
def test_it_has_the_standard_way_in(name):
    module = importlib.import_module(f"pipelines.{name}.export")
    assert list(inspect.signature(module.run).parameters) == ["run"]


@every_export
def test_it_uses_the_shared_runner(name):
    assert {"shared.export.runner", "shared.export.marts"} <= helpers.imports(name, "export")
    calls = [call for call, _ in helpers.calls(name, "export")]
    assert "dlt.pipeline" not in calls, "Use a pipeline from shared.export.runner instead"


@every_export
def test_it_only_reads_marts(name):
    found = set(re.findall(r"\b(?:src|stg|int|mrt|snp)__\w+", helpers.texts(name, "export")))
    assert [table for table in found if not table.startswith("mrt__")] == []
    readme = helpers.readme(name)
    if readme.status == "built":
        entries = readme.tables("Data export").values()
        assert found == set().union(*(helpers.listed(fields["Upstream"]) for fields in entries))


@every_export
def test_it_has_tests(name):
    assert helpers.test_count(name, "tests/test_export.py"), "Add tests to tests/test_export.py"
