import gcsfs
import google.auth
import pytest
from google.auth import impersonated_credentials
from google.auth.credentials import AnonymousCredentials

from pipelines import common

# Kept from before the no_cloud fixture replaces it.
google_credentials = common.google_credentials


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
        {"CLAUDE_CODE_REMOTE": "true", "GITHUB_REF": "refs/heads/main"},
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


def test_claude_cloud_uses_a_placeholder_login(monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_REMOTE", "true")
    monkeypatch.setattr(google.auth, "default", lambda **_: pytest.fail("it looked for a login"))
    credentials = google_credentials()
    assert credentials.valid
    assert credentials.expiry is None
    # dlt and gcsfs both have to accept it as it is, without checking or refreshing it.
    monkeypatch.setenv("GCP_PROJECT_ID", "project")
    assert common.dlt_credentials(credentials).to_native_credentials() is credentials
    files = gcsfs.GCSFileSystem(**common.gcs_options(credentials), skip_instance_cache=True)
    assert files.credentials.credentials is credentials
    assert files.session_kwargs == {"trust_env": True}


@pytest.mark.parametrize("remote", [None, "true"])
def test_github_keeps_its_own_login(monkeypatch, remote):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    if remote:
        monkeypatch.setenv("CLAUDE_CODE_REMOTE", remote)
    login = AnonymousCredentials()
    monkeypatch.setattr(google.auth, "default", lambda **_: (login, None))
    assert google_credentials() is login
    assert common.gcs_options(login) == {"token": login}


def test_laptop_acts_as_the_service_account(monkeypatch):
    monkeypatch.setenv("GCP_SERVICE_ACCOUNT", "agent@example.com")
    monkeypatch.setattr(google.auth, "default", lambda **_: (AnonymousCredentials(), None))
    credentials = google_credentials()
    assert isinstance(credentials, impersonated_credentials.Credentials)
    assert credentials.service_account_email == "agent@example.com"
    assert common.gcs_options(credentials) == {"token": credentials}
