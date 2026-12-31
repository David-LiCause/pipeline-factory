import pytest

from pipelines import common


def test_dev_and_prod_names_never_mix():
    dev, prod = common.Run("trials"), common.Run("trials", env="prod")
    assert (dev.dataset, prod.dataset) == ("trials_dev", "trials")
    assert dev.pipeline_name != prod.pipeline_name
    assert common.Run("trials", limit=1).pipeline_name not in (dev.pipeline_name, "trials_prod")


def test_bucket_folders(monkeypatch):
    monkeypatch.setenv("GCP_BUCKET", "bucket")
    assert common.Run("trials").bucket_url("raw") == "gs://bucket/trials/dev/raw"


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"GITHUB_REF": "refs/heads/main"},
        {"GITHUB_ACTIONS": "true", "GITHUB_REF": "refs/heads/feature"},
        {"GITHUB_ACTIONS": "true", "GITHUB_REF": "refs/pull/2/merge"},
    ],
)
def test_prod_is_refused_outside_main(monkeypatch, env):
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(SystemExit, match="Refusing"):
        common.main("trials", lambda run: pytest.fail("it ran"), ["--env", "prod"])


def test_prod_runs_on_main(monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    runs = []
    common.main("trials", runs.append, ["--env", "prod"])
    assert runs == [common.Run("trials", env="prod")]


@pytest.mark.parametrize("args", [["--limit", "0"], ["--limit", "1", "--env", "prod"]])
def test_bad_limits_are_refused(args):
    with pytest.raises(SystemExit):
        common.main("trials", lambda run: pytest.fail("it ran"), args)


def test_errors_are_not_swallowed():
    def fail(run):
        raise RuntimeError("load failed")

    with pytest.raises(RuntimeError, match="load failed"):
        common.main("trials", fail, [])
