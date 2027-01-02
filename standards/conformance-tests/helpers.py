"""Finds pipelines, and reads their READMEs, code and dbt projects, for the tests in this folder.

Set PIPELINES_ROOT to check another folder named pipelines/, which is how the checks are tested.
"""

from __future__ import annotations

import ast
import functools
import os
import sys
from collections.abc import Iterator
from pathlib import Path

from shared import dbt
from shared.readme import PROPOSED, Readme, entry_for, listed, parse_readme
from shared.settings import ROOT

# Parts of shared/readme.py that the tests use from here.
__all__ = ["PROPOSED", "entry_for", "listed", "parse_readme"]

PIPELINES_ROOT = Path(os.environ.get("PIPELINES_ROOT", ROOT / "pipelines")).resolve()
# Code is imported as pipelines.<name>, from whichever folder is being checked.
sys.path.insert(0, str(PIPELINES_ROOT.parent))

# What tools leave behind. None of it is in git.
GENERATED = {"__pycache__", "target", "logs", "dbt_packages", ".user.yml", ".DS_Store"}


def files_in(folder: Path) -> Iterator[Path]:
    """Every file under a folder that a person or an agent wrote, relative to it."""
    for file in sorted(folder.rglob("*")):
        path = file.relative_to(folder)
        if file.is_file() and not GENERATED.intersection(path.parts):
            yield path


def pipelines(having: str = "") -> list[str]:
    """The pipelines to check, or only those that have a step, such as "export"."""
    folders = (path for path in sorted(PIPELINES_ROOT.iterdir()) if path.is_dir())
    return [
        folder.name
        for folder in folders
        if folder.name not in GENERATED and any(files_in(folder / having))
    ]


def read(name: str, path: str) -> str:
    return (PIPELINES_ROOT / name / path).read_text()


# The README, which shared/readme.py parses


@functools.cache
def readme(name: str) -> Readme:
    exists = (PIPELINES_ROOT / name / "README.md").exists()
    return parse_readme(read(name, "README.md") if exists else "", name)


# Python code


def trees(name: str, folder: str) -> list[ast.Module]:
    return [ast.parse(file.read_text()) for file in (PIPELINES_ROOT / name / folder).glob("*.py")]


def calls(name: str, folder: str) -> list[tuple[str, dict[str, str]]]:
    """Every function call, as written, such as ("runner.load", {"min_rows": "MIN_ROWS"})."""
    return [
        (ast.unparse(node.func), {str(k.arg): ast.unparse(k.value) for k in node.keywords})
        for tree in trees(name, folder)
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
    ]


def imports(name: str, folder: str) -> set[str]:
    """Everything imported, in full, such as "shared.ingest.runner"."""
    found = set()
    for tree in trees(name, folder):
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                found.update(f"{node.module}.{alias.name}" for alias in node.names)
            elif isinstance(node, ast.Import):
                found.update(alias.name for alias in node.names)
    return found


def texts(name: str, folder: str) -> str:
    """Every string in the code, such as its SQL, without comments or docstrings."""
    found = []
    for tree in trees(name, folder):
        docstrings = {
            id(node.value)
            for node in ast.walk(tree)
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
        }
        found += [
            node.value
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstrings
        ]
    return "\n".join(found)


def test_count(name: str, file: str) -> int:
    path = PIPELINES_ROOT / name / file
    tree = ast.parse(path.read_text() if path.exists() else "")
    return sum(
        isinstance(node, ast.FunctionDef) and node.name.startswith("test_") for node in tree.body
    )


# dbt


@functools.cache
def manifest(name: str) -> dict:
    return dbt.manifest(PIPELINES_ROOT / name / "transform")


def lineage(name: str) -> dict[str, set[str]]:
    """For each mart and snapshot entry, the source tables, snapshots and marts it's built from.

    Goes past stg and int models, which the README doesn't list.
    """
    graph, entries = manifest(name), readme(name).entries
    known = {**entries.get("Data ingest", {}), **entries.get("Data transform", {})}
    nodes = graph["nodes"] | graph["sources"]

    def nearest(node: dict) -> set[str]:
        found = set()
        for parent in (nodes[key] for key in node["depends_on"]["nodes"]):
            if parent["name"].startswith(("src__", "mrt__", "snp__")):
                found.add(entry_for(parent["name"], known))
            elif parent["resource_type"] != "source":  # dlt's own tables, such as _dlt_loads
                found |= nearest(parent)
        return found

    result: dict[str, set[str]] = {}
    for node in graph["nodes"].values():
        if node["resource_type"] in ("model", "snapshot"):
            if node["name"].startswith(("mrt__", "snp__")):
                entry = entry_for(node["name"], known)
                result.setdefault(entry, set()).update(nearest(node) - {entry})
    return result
