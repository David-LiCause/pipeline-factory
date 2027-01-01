import csv

import pytest

from pipelines.hugging_face.export import pipeline
from shared.settings import Run

FILE = "hugging_face/dev/export/repo_summary/latest.csv"


def repos(*counts):
    return [
        {
            "repo_summary_key": f"k{i}",
            "repo_type": "model",
            "task": "No task given",
            "repo_count": n,
            "downloads_30d": 1,
            "likes": 1,
        }
        for i, n in enumerate(counts)
    ]


def test_the_file_is_replaced_on_each_run(mart, bucket):
    for counts in ([5, 6, 7], [8, 9]):
        mart.rows = repos(*counts)
        pipeline.run(Run(pipeline.NAME))
    with (bucket / FILE).open() as file:
        rows = list(csv.DictReader(file))
    assert [row["repo_count"] for row in rows] == ["8", "9"]
    assert list(rows[0])[: len(pipeline.COLUMNS)] == list(pipeline.COLUMNS)


@pytest.mark.parametrize(("rows", "problem"), [(0, "is empty"), (4, "over 3 rows")])
def test_a_bad_summary_keeps_the_last_file(mart, bucket, monkeypatch, rows, problem):
    monkeypatch.setattr(pipeline, "MAX_ROWS", 3)
    mart.rows = repos(5)
    pipeline.run(Run(pipeline.NAME))
    before = (bucket / FILE).read_text()
    mart.rows = repos(*range(rows))
    with pytest.raises(Exception, match=problem):
        pipeline.run(Run(pipeline.NAME))
    assert (bucket / FILE).read_text() == before
