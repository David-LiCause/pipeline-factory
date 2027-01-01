from datetime import date

import dlt
import pytest

from pipelines.clinicaltrials_gov.export import pipeline
from shared.clients import supabase
from shared.settings import Run


@pytest.fixture
def exported(mart, supabase_db):
    """Get what's in Supabase, and let the made-up mart filter by load ID."""
    mart.keep = lambda row, params: row["dlt_load_id"] > params["last_load_id"]
    return lambda: supabase_db(
        "select nct_id, overall_status from clinicaltrials_gov__dev.trials order by 1"
    )


def trial(nct_id, status, load):
    row = dict.fromkeys(pipeline.COLUMNS)
    return row | {
        "nct_id": nct_id,
        "overall_status": status,
        "start_date": date(2026, 1, 1),
        "dlt_load_id": load,
    }


def test_only_changed_trials_are_sent(mart, exported):
    run = Run(pipeline.NAME)
    mart.rows = [trial("NCT1", "RECRUITING", "100.1"), trial("NCT2", "RECRUITING", "100.1")]
    pipeline.run(run)
    mart.rows = [trial("NCT1", "RECRUITING", "100.1"), trial("NCT2", "COMPLETED", "200.1")]
    pipeline.run(run)
    assert exported() == [("NCT1", "RECRUITING"), ("NCT2", "COMPLETED")]

    since = [q[1]["query"]["queryParameters"][0]["parameterValue"]["value"] for q in mart.queries]
    assert since == ["0", "100.1"]


def test_a_run_with_no_changes_keeps_every_row(mart, exported):
    mart.rows = [trial("NCT1", "RECRUITING", "100.1")]
    for _ in range(3):
        pipeline.run(Run(pipeline.NAME))
    assert exported() == [("NCT1", "RECRUITING")]


def test_full_removes_old_trials_and_resets_the_bookmark(mart, exported):
    run = Run(pipeline.NAME)
    mart.rows = [trial("NCT1", "RECRUITING", "300.1"), trial("NCT2", "RECRUITING", "300.1")]
    pipeline.run(run)
    mart.rows = [trial("NCT1", "COMPLETED", "200.1")]  # a lower load ID than the bookmark
    pipeline.run(Run(pipeline.NAME, full=True))
    assert exported() == [("NCT1", "COMPLETED")]

    mart.rows.append(trial("NCT3", "RECRUITING", "250.1"))
    pipeline.run(run)
    assert exported() == [("NCT1", "COMPLETED"), ("NCT3", "RECRUITING")]


@pytest.mark.parametrize("full", [True, False])
def test_an_empty_trials_mart_fails_and_changes_nothing(mart, exported, full):
    if full:
        mart.rows = [trial("NCT1", "RECRUITING", "100.1")]
        pipeline.run(Run(pipeline.NAME))
        mart.rows = []
    with pytest.raises(Exception, match="mrt__trials is empty"):
        pipeline.run(Run(pipeline.NAME, full=full))
    if full:
        assert exported() == [("NCT1", "RECRUITING")]


def test_a_failed_export_does_not_move_the_bookmark(mart, exported, monkeypatch):
    run = Run(pipeline.NAME)
    mart.rows = [trial("NCT1", "RECRUITING", "100.1")]
    pipeline.run(run)
    mart.rows = [trial("NCT1", "COMPLETED", "200.1")]
    with monkeypatch.context() as patch:

        def fail(*args, **kwargs):
            raise RuntimeError("connection lost")

        patch.setattr(dlt.Pipeline, "load", fail)
        with pytest.raises(RuntimeError, match="connection lost"):
            pipeline.run(run)
    pipeline.run(run)
    assert exported() == [("NCT1", "COMPLETED")]


def test_fails_when_supabase_is_nearly_full(mart, exported, monkeypatch):
    mart.rows = [trial("NCT1", "RECRUITING", "100.1")]
    monkeypatch.setattr(supabase, "database_bytes", lambda pipeline: 401 * 1024**2)
    with pytest.raises(RuntimeError, match="401 MB"):
        pipeline.run(Run(pipeline.NAME))
