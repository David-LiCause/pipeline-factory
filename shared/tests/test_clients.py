from types import SimpleNamespace

import gcsfs
import google.auth
import pytest
from google.auth import impersonated_credentials
from google.auth.credentials import AnonymousCredentials
from psycopg2.extensions import parse_dsn

from shared.clients import bigquery, supabase
from shared.clients import google as login
from shared.encryption import SUPABASE_CERTIFICATE
from shared.settings import Run

# Kept from before the no_cloud fixture replaces it.
google_credentials = login.google_credentials
THIRTY_DAYS = 30 * 24 * 60 * 60 * 1000


@pytest.fixture
def datasets(monkeypatch):
    """A stand-in for BigQuery. Set `found` to settings that a dataset already has."""
    fake = SimpleNamespace(project="project", found={}, made=[], updated=[])

    def create_dataset(wanted, exists_ok):
        assert exists_ok
        settings = {
            "location": wanted.location,
            "default_table_expiration_ms": wanted.default_table_expiration_ms,
        }
        fake.made.append((wanted.dataset_id, *settings.values()))
        return SimpleNamespace(**settings | fake.found)

    def update_dataset(dataset, fields):
        fake.updated.append({field: getattr(dataset, field) for field in fields})

    fake.create_dataset, fake.update_dataset = create_dataset, update_dataset
    monkeypatch.setattr(bigquery, "client", lambda: fake)
    return fake


def test_dev_tables_expire_and_prd_tables_do_not(datasets):
    bigquery.ensure_datasets(Run("trials"))
    bigquery.ensure_datasets(Run("trials", env="prd"))
    assert datasets.made == [
        ("trials__dev", "us-central1", THIRTY_DAYS),
        ("trials__prd", "us-central1", None),
    ]
    assert datasets.updated == []


def test_merging_adds_a_staging_dataset(datasets):
    bigquery.ensure_datasets(Run("trials"), merges=True)
    assert [name for name, *_ in datasets.made] == ["trials__dev", "trials__dev_staging"]


@pytest.mark.parametrize(
    ("env", "found", "wanted"), [("dev", None, THIRTY_DAYS), ("prd", THIRTY_DAYS, None)]
)
def test_a_wrong_expiry_is_corrected(datasets, env, found, wanted):
    datasets.found = {"default_table_expiration_ms": found}
    bigquery.ensure_datasets(Run("trials", env=env))
    assert datasets.updated == [{"default_table_expiration_ms": wanted}]


def test_a_dataset_in_the_wrong_region_stops_the_run(datasets):
    datasets.found = {"location": "US"}
    with pytest.raises(RuntimeError, match="trials__dev is in US, not us-central1"):
        bigquery.ensure_datasets(Run("trials"))


def test_claude_cloud_uses_a_placeholder_login(monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_REMOTE", "true")
    monkeypatch.setattr(google.auth, "default", lambda **_: pytest.fail("it looked for a login"))
    credentials = google_credentials()
    assert credentials.valid
    assert credentials.expiry is None
    # dlt and gcsfs both have to accept it as it is, without checking or refreshing it.
    monkeypatch.setenv("GCP_PROJECT_ID", "project")
    assert login.dlt_credentials(credentials).to_native_credentials() is credentials
    files = gcsfs.GCSFileSystem(**login.gcs_options(credentials), skip_instance_cache=True)
    assert files.credentials.credentials is credentials
    assert files.session_kwargs == {"trust_env": True}


@pytest.mark.parametrize("remote", [None, "true"])
def test_github_keeps_its_own_login(monkeypatch, remote):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    if remote:
        monkeypatch.setenv("CLAUDE_CODE_REMOTE", remote)
    credentials = AnonymousCredentials()
    monkeypatch.setattr(google.auth, "default", lambda **_: (credentials, None))
    assert google_credentials() is credentials
    assert login.gcs_options(credentials) == {"token": credentials}


def test_laptop_acts_as_the_service_account(monkeypatch):
    monkeypatch.setenv("GCP_SERVICE_ACCOUNT", "agent@example.com")
    monkeypatch.setattr(google.auth, "default", lambda **_: (AnonymousCredentials(), None))
    credentials = google_credentials()
    assert isinstance(credentials, impersonated_credentials.Credentials)
    assert credentials.service_account_email == "agent@example.com"
    assert login.gcs_options(credentials) == {"token": credentials}


@pytest.mark.parametrize(
    "url",
    ["postgresql://someone:hunter2@127.0.0.1:1/postgres", "hunter2", "mysql://a:hunter2@b/c"],
)
def test_supabase_errors_hide_the_connection_string(url):
    with pytest.raises(SystemExit) as error:
        supabase.supabase_credentials(url)
    assert "SUPABASE_DB_URL" in str(error.value)
    assert "hunter2" not in str(error.value) and "someone" not in str(error.value)
    assert error.value.__context__ is None  # nothing else is printed with it


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("a.pooler.supabase.com/postgres", ("verify-full", str(SUPABASE_CERTIFICATE))),
        (
            "a.pooler.supabase.com/postgres?sslmode=disable&sslrootcert=other",
            ("verify-full", str(SUPABASE_CERTIFICATE)),
        ),
        ("localhost/postgres", ("require", None)),
        ("localhost/postgres?sslmode=disable", ("disable", None)),
    ],
)
def test_the_export_checks_that_the_server_is_supabase(monkeypatch, address, expected):
    asked = []
    monkeypatch.setattr(
        supabase.psycopg2, "connect", lambda dsn: asked.append(dsn) or SimpleNamespace(close=int)
    )
    credentials = supabase.supabase_credentials(f"postgresql://u:p@{address}")
    # dlt connects with the same address.
    assert asked == [credentials.to_native_representation()]
    options = parse_dsn(asked[0])
    assert (options["sslmode"], options.get("sslrootcert")) == expected


@pytest.mark.parametrize(("megabytes", "fails"), [(399, False), (401, True)])
def test_fails_when_supabase_is_nearly_full(monkeypatch, megabytes, fails):
    monkeypatch.setattr(supabase, "database_bytes", lambda pipeline: megabytes * 1024**2)
    if fails:
        with pytest.raises(RuntimeError, match="401 MB"):
            supabase.check_database_size(None)
    else:
        supabase.check_database_size(None)
