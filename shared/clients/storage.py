"""Opens the Cloud Storage bucket."""

from __future__ import annotations

import gcsfs

from shared.clients import google


def file_system() -> gcsfs.GCSFileSystem:
    return gcsfs.GCSFileSystem(**google.gcs_options(google.google_credentials()))
