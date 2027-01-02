"""The hosted API has only the files that `vercel.json` keeps, and no dlt or dbt. It must show the
same as the full repo.

A missing file wouldn't cause an error: each pipeline would just show fewer built steps.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import PurePath

from fastapi.testclient import TestClient
from pipeline_factory_api.main import app

from shared.settings import ROOT

CONFIG = json.loads((ROOT / "vercel.json").read_text())
ENTRY_FILE = CONFIG["services"]["api"]["entrypoint"]

# Prints what the list and each pipeline's route returned, as JSON.
SCRIPT = """
import json, runpy, sys

for name in ("dlt", "dbt", "google", "psycopg", "dotenv", "pandas", "yaml"):
    sys.modules[name] = None  # so importing it fails
app = runpy.run_path(sys.argv[1])["app"]
from fastapi.testclient import TestClient

client = TestClient(app)
pipelines = client.get("/api/pipelines").json()
print(json.dumps({
    "list": pipelines,
    "pages": [client.get(f"/api/pipelines/{p['name']}").json() for p in pipelines],
    "unknown": [client.get(f"/api/{path}").status_code for path in ("", "nope", "pipelines/nope")],
}))
"""


def kept_files() -> list[str]:
    """Every file in the repo that `vercel.json` doesn't leave out of the API."""
    command = ["git", "ls-files", "--cached", "--others", "--exclude-standard"]
    files = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True).stdout
    excluded = CONFIG["services"]["api"]["functions"][ENTRY_FILE]["excludeFiles"]
    assert len(excluded) <= 256, "Vercel refuses a longer one"
    patterns = excluded.removeprefix("{").removesuffix("}").split(",")
    assert not re.search(r"[{}!?\[(]", "".join(patterns)), "this test only reads * and **"
    return [
        file
        for file in files.splitlines()
        if (ROOT / file).is_file() and not any(PurePath(file).full_match(p) for p in patterns)
    ]


def test_it_shows_the_same_as_the_full_repo(tmp_path):
    files = kept_files()
    assert ENTRY_FILE in files
    assert "shared/run.py" not in files
    for file in files:
        copy = tmp_path / "repo" / file
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / file, copy)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    result = subprocess.run(
        [sys.executable, "-c", SCRIPT, str(tmp_path / "repo" / ENTRY_FILE)],
        cwd=elsewhere,  # it must not depend on the current folder
        env={"PATH": os.environ["PATH"]},  # or on a login or setting
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    hosted = json.loads(result.stdout)

    client = TestClient(app)
    pipelines = client.get("/api/pipelines").json()
    assert pipelines and hosted["list"] == pipelines
    assert hosted["pages"] == [
        client.get(f"/api/pipelines/{pipeline['name']}").json() for pipeline in pipelines
    ]
    assert hosted["unknown"] == [404, 404, 404]


def test_only_api_paths_go_to_the_api():
    def service(path: str) -> str:
        """The first rule that matches decides. These rules are plain regular expressions."""
        rules = CONFIG["rewrites"]
        return next(
            rule["destination"]["service"] for rule in rules if re.fullmatch(rule["source"], path)
        )

    assert {service(path) for path in ("/api", "/api/", "/api/pipelines", "/api/nope")} == {"api"}
    assert {service(path) for path in ("/", "/pipelines/hugging_face", "/apix")} == {"web"}
    # A path that isn't a file opens the app, which then shows the right page.
    assert CONFIG["services"]["web"]["rewrites"] == [
        {"source": "/(.*)", "destination": "/index.html"}
    ]
