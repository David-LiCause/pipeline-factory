from datetime import date

import pytest

from pipelines.clinicaltrials_gov.export import pipeline
from shared.clients import supabase
from shared.settings import Run


@pytest.fixture
def exported(mart, supabase_db):
    """Get what's in Supabase after an export."""
    return lambda: supabase_db(
        "select nct_id, overall_status from clinicaltrials_gov__dev.trials order by 1"
    )


def trial(nct_id, status):
    row = dict.fromkeys(pipeline.COLUMNS)
    return row | {"nct_id": nct_id, "overall_status": status, "start_date": date(2026, 1, 1)}


@pytest.mark.parametrize("full", [False, True])
def test_each_run_replaces_the_table(mart, exported, full):
    mart.rows = [trial("NCT1", "RECRUITING"), trial("NCT2", "RECRUITING")]
    pipeline.run(Run(pipeline.NAME))
    # The first trial changes, the second leaves the source, and a third is new.
    mart.rows = [trial("NCT1", "COMPLETED"), trial("NCT3", "RECRUITING")]
    pipeline.run(Run(pipeline.NAME, full=full))
    assert exported() == [("NCT1", "COMPLETED"), ("NCT3", "RECRUITING")]


def test_a_second_run_adds_no_duplicates(mart, exported):
    mart.rows = [trial("NCT1", "RECRUITING")]
    for _ in range(2):
        pipeline.run(Run(pipeline.NAME))
    assert exported() == [("NCT1", "RECRUITING")]


def test_an_empty_mart_keeps_the_last_export(mart, exported):
    mart.rows = [trial("NCT1", "RECRUITING")]
    pipeline.run(Run(pipeline.NAME))
    mart.rows = []
    with pytest.raises(Exception, match="mrt__trials is empty"):
        pipeline.run(Run(pipeline.NAME))
    assert exported() == [("NCT1", "RECRUITING")]


def test_a_column_with_no_values_still_exists(mart, supabase_db):
    mart.rows = [trial("NCT1", "RECRUITING")]
    pipeline.run(Run(pipeline.NAME))
    found = supabase_db("select why_stopped, is_open from clinicaltrials_gov__dev.trials")
    assert found == [(None, None)]


def test_it_fails_when_supabase_is_nearly_full(mart, exported, monkeypatch):
    mart.rows = [trial("NCT1", "RECRUITING")]
    monkeypatch.setattr(supabase, "database_bytes", lambda pipeline: 401 * 1024**2)
    with pytest.raises(RuntimeError, match="401 MB"):
        pipeline.run(Run(pipeline.NAME))
