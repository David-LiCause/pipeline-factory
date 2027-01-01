"""The Google login, in the forms that each library needs."""

from __future__ import annotations

import os
import warnings

import google.auth
from dlt.common.configuration.specs.gcp_credentials import (
    GcpDefaultCredentials,
    GcpServiceAccountCredentials,
)
from google.auth import impersonated_credentials
from google.auth.credentials import Credentials
from google.oauth2.credentials import Credentials as TokenCredentials

from shared.settings import setting

SCOPES = ["https://www.googleapis.com/auth/cloud-platform"]


def in_claude_cloud() -> bool:
    """Whether this is a Claude Code cloud session, where a proxy adds the Google login."""
    on_github = os.environ.get("GITHUB_ACTIONS") == "true"
    return os.environ.get("CLAUDE_CODE_REMOTE") == "true" and not on_github


def google_credentials() -> Credentials:
    """Credentials for the agent service account.

    GitHub Actions is already logged in as it. Locally, your own login is exchanged for
    short-lived access as the service account, so nothing is saved to disk. In a Claude Code
    cloud session, the proxy swaps this placeholder for the real login after requests leave.
    """
    if in_claude_cloud():
        return TokenCredentials("added-by-the-proxy")  # no expiry, so it's never refreshed
    with warnings.catch_warnings():
        # Your own login only signs in as the service account, so its quota doesn't matter.
        warnings.filterwarnings("ignore", message=".*without a quota project.*")
        source, _ = google.auth.default(scopes=SCOPES)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return source
    return impersonated_credentials.Credentials(
        source_credentials=source,
        target_principal=setting("GCP_SERVICE_ACCOUNT"),
        target_scopes=SCOPES,
    )


def dlt_credentials(credentials: Credentials) -> GcpServiceAccountCredentials:
    """The same login in the form dlt expects. It rejects impersonated logins passed directly."""
    config = GcpServiceAccountCredentials(project_id=setting("GCP_PROJECT_ID"))
    GcpDefaultCredentials.parse_native_representation(config, credentials)
    return config


def gcs_options(credentials: Credentials) -> dict:
    """Options for gcsfs, which opens the bucket."""
    options: dict = {"token": credentials}
    if in_claude_cloud():
        # Unlike Google's own clients, gcsfs ignores HTTPS_PROXY unless told to use it.
        options["session_kwargs"] = {"trust_env": True}
    return options
