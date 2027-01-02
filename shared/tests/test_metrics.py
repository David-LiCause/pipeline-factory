import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from shared import metrics
from shared import run as command_line
from shared.clients import bigquery
from shared.settings import Run

NOON = datetime(2027, 1, 1, 12, tzinfo=UTC)
TIB = 1024**4


@pytest.fixture
def jobs(monkeypatch):
    """Stands in for BigQuery's list of jobs: add jobs to it with `jobs.add`."""
    fake = SimpleNamespace(all=[])

    def add(query, size, minute=0, job_type="query"):
        created = NOON + timedelta(minutes=minute)
        fake.all.append(
            SimpleNamespace(
                query=query, total_bytes_billed=size, job_type=job_type, created=created
            )
        )

    def list_jobs(min_creation_time, max_creation_time):
        return [j for j in fake.all if min_creation_time <= j.created <= max_creation_time]

    fake.add = add
    monkeypatch.setattr(bigquery, "client", lambda: SimpleNamespace(list_jobs=list_jobs))
    return fake


def test_only_this_pipelines_queries_in_the_window_count(jobs):
    jobs.add("select * from `p.trials__dev.src__a`", 10)
    jobs.add("merge trials__dev.a using trials__dev_staging.a", 20)
    jobs.add("delete from `p`.`trials__dev_staging`.`a`", 40)
    jobs.add("select 1 from trials__dev.a", None)  # free, or still running
    jobs.add("select * from other_trials__dev.a", 1000)
    jobs.add("select * from trials__dev_old.a", 1000)
    jobs.add("select * from trials__prd.a", 1000)
    jobs.add("select * from trials__dev.a", 1000, minute=10)
    load = SimpleNamespace(job_type="load", created=NOON)  # has no query, and is free
    jobs.all.append(load)
    assert metrics.billed_bytes(Run("trials"), NOON, NOON + timedelta(minutes=5)) == 70


def test_cost_covers_each_steps_last_run(jobs, monkeypatch):
    monkeypatch.setattr(command_line, "has_step", lambda name, step: True)
    command_line.RUNS.mkdir(parents=True)
    times = {"started": NOON.isoformat(), "finished": (NOON + timedelta(minutes=1)).isoformat()}
    later = {key: (NOON + timedelta(minutes=5)).isoformat() for key in ("started", "finished")}
    record = {"ingest": times | {"full": True}, "transform": later | {"full": False}}
    command_line.runs_file("trials").write_text(json.dumps(record))
    jobs.add("select 1 from trials__dev.a", TIB // 100)
    jobs.add("select 1 from trials__dev.a", TIB // 50, minute=5)
    assert metrics.cost("trials") == (
        "$0.1875 (ingest $0.0625, 10,486 MiB, full run Jan 1; "
        "transform $0.1250, 20,972 MiB, normal run Jan 1; export not run)"
    )


def test_cost_without_a_dev_run_says_so():
    assert metrics.cost("trials") == "Not run"


@pytest.mark.parametrize(
    ("size", "expected"), [(0, "$0"), (10 * 1024**2, "under $0.0001"), (TIB, "$6.2500")]
)
def test_small_costs_are_not_shown_as_zero(size, expected):
    assert metrics.usd(size) == expected


def make_test(name, model, column=None, severity="ERROR", where=None, **kwargs):
    return {
        "resource_type": "test",
        "package_name": "trials",
        "test_metadata": {"name": name, "kwargs": kwargs},
        "attached_node": model,
        "column_name": column,
        "config": {"severity": severity, "where": where},
        "depends_on": {"nodes": [model]},
    }


def test_which_models_have_tests_and_keys():
    models = ["one_key", "two_columns", "no_unique", "warns", "filtered", "unit_only", "nothing"]
    pair = {"combination_of_columns": ["a", "b"]}
    tests = [
        make_test("unique", "one_key", "id"),
        make_test("not_null", "one_key", "id"),
        make_test("unique_combination_of_columns", "two_columns", **pair),
        make_test("not_null", "two_columns", "a"),
        make_test("not_null", "two_columns", "b"),
        make_test("not_null", "no_unique", "id"),
        make_test("unique", "warns", "id", severity="warn"),
        make_test("not_null", "warns", "id"),
        make_test("unique", "filtered", "id", where="id > 1"),
        make_test("not_null", "filtered", "id"),
    ]
    nodes = {m: {"resource_type": "model", "package_name": "trials"} for m in models}
    nodes["from_a_package"] = {"resource_type": "model", "package_name": "dbt_utils"}
    manifest = {
        "metadata": {"project_name": "trials"},
        "nodes": nodes | {f"test{n}": test for n, test in enumerate(tests)},
        "unit_tests": {"u": {"depends_on": {"nodes": ["unit_only"]}}},
    }
    assert metrics.built_models(manifest).keys() == set(models)
    assert metrics.tested_models(manifest) == set(models) - {"nothing"}
    assert metrics.models_with_keys(manifest) == {"one_key", "two_columns"}


def test_the_table_is_ready_to_paste(monkeypatch, capsys):
    monkeypatch.setattr(metrics, "load_dotenv", lambda *args: None)
    monkeypatch.setattr(metrics, "python_coverage", lambda tests, code: f"{tests} {code}")
    metrics.main(["shared"])
    assert capsys.readouterr().out.splitlines() == [
        "| | Result | Before | Target |",
        "| --- | --- | --- | --- |",
        "| **Python coverage** | shared/tests ['shared'] | | |",
    ]
    for args in (["nope"], [], ["--save", "shared"]):
        with pytest.raises(SystemExit):
            metrics.main(args)


def test_coverage_leaves_out_the_tests():
    """Runs the real thing on CMS, whose tests are quick."""
    folder = "pipelines/cms_medicare_ncd"
    result = metrics.python_coverage(f"{folder}/tests", [f"{folder}/ingest"])
    assert result.endswith("lines") and not result.startswith("0%")


def test_passed_failed_and_crashed_tests_are_counted(tmp_path):
    (tmp_path / "test_some.py").write_text(
        "import pytest\n"
        "def test_good(): pass\n"
        "def test_bad(): assert False\n"
        "def test_crash(missing_fixture): pass\n"
        "@pytest.mark.skip\n"
        "def test_skipped(): pass\n"
    )
    found = metrics.run_tests(str(tmp_path), ["pipelines/cms_medicare_ncd/ingest"])
    assert (found.passed, found.failed) == (1, 2)
    assert found.lines_total > 0
    assert "test_bad" in found.problem
    with pytest.raises(SystemExit, match="failed"):
        metrics.python_coverage(str(tmp_path), ["pipelines/cms_medicare_ncd/ingest"])
