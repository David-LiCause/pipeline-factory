"""The API as Vercel runs it: from source, with only the packages in the `app` group.

It reads the pipelines' folders from the repo. `vercel.json` says which files to leave out.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "apps/api/src")]

from pipeline_factory_api.main import app  # noqa: E402 - needs the paths above

__all__ = ["app"]
