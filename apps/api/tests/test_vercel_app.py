"""The hosted API has only the files that `vercel.json` keeps, and the `app` group's packages. It
must show the same as the full repo, but never start a run.

A missing file wouldn't cause an error: each pipeline would just show fewer built steps
or tables.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import PurePath

from fastapi.testclient import TestClient
from pipeline_factory_api.database import URL_VAR
from pipeline_factory_api.main import app

from shared.settings import ROOT

CONFIG = json.loads((ROOT / "vercel.json").read_text())
ENTRY_FILE = CONFIG["services"]["api"]["entrypoint"]

# Prints what the list and each pipeline's routes returned, as JSON.
SCRIPT = """
import json, runpy, sys

for name in ("dlt", "dbt", "google", "psycopg", "dotenv", "pandas", "yaml"):
    sys.modules[name] = None  # so importing it fails
app = runpy.run_path(sys.argv[1])["app"]
import psycopg2  # the one database package that the app group has
from fastapi.testclient import TestClient

# As the app's own page would ask, from this machine.
headers = {"sec-fetch-site": "same-origin"}
client = TestClient(app, base_url="http://localhost", headers=headers)
pipelines = client.get("/api/pipelines").json()
print(json.dumps({
    "list": pipelines,
    "pages": [client.get(f"/api/pipelines/{p['name']}").json() for p in pipelines],
    "metrics": [client.get(f"/api/pipelines/{p['name']}/metrics").json() for p in pipelines],
    "runs": [
        client.request(method, f"/api/pipelines/{p['name']}/runs/{check}").status_code
        for p in pipelines for check in ("cost", "coverage") for method in ("GET", "POST")
    ],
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


def test_it_shows_the_same_as_the_full_repo(tmp_path, results):
    results.run("ingest", cost_usd=1)
    results.run("transform", cost_usd=2)
    results.coverage(lines_covered=3, lines_total=4)
    files = kept_files()
    assert ENTRY_FILE in files
    assert "shared/run.py" not in files
    assert "shared/supabase-ca.crt" in files  # without it, the API can't connect to Supabase
    for file in files:
        copy = tmp_path / "repo" / file
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / file, copy)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    result = subprocess.run(
        [sys.executable, "-c", SCRIPT, str(tmp_path / "repo" / ENTRY_FILE)],
        cwd=elsewhere,  # it must not depend on the current folder
        # Or on any other setting.
        env={"PATH": os.environ["PATH"], URL_VAR: results.url},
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
    assert hosted["metrics"] == [
        client.get(f"/api/pipelines/{pipeline['name']}/metrics").json() for pipeline in pipelines
    ]
    shown = {p["name"]: found for p, found in zip(pipelines, hosted["metrics"], strict=True)}
    assert shown["cms_medicare_ncd"]["cost"]["run"]["total_usd"] == 3
    assert shown["cms_medicare_ncd"]["coverage"]["run"]["lines_covered"] == 3
    assert all(found["can_run"] == [] for found in shown.values())
    assert set(hosted["runs"]) == {403}
    assert hosted["unknown"] == [404, 404, 404]


def test_the_hosted_install_has_the_database_package():
    """The test above uses this environment, which has it either way."""
    groups = tomllib.loads((ROOT / "pyproject.toml").read_text())["dependency-groups"]
    assert any(package.startswith("psycopg2-binary") for package in groups["app"])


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


def test_every_response_has_the_browser_protections():
    """Each service has its own copy, which is the form that Vercel documents for services."""
    for service in CONFIG["services"].values():
        (rule,) = service["headers"]
        assert rule["source"] == "/(.*)"
        headers = {header["key"]: header["value"] for header in rule["headers"]}
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
        policy = headers["Content-Security-Policy"].split("; ")
        assert {"default-src 'self'", "object-src 'none'", "frame-ancestors 'none'"} <= set(policy)
        # Only styles can be inline, because the Mermaid graphs need them.
        assert [part for part in policy if "unsafe" in part] == ["style-src 'self' 'unsafe-inline'"]
