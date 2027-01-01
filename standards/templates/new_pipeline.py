"""Adds one part of a new pipeline from the templates in this folder.

uv run python standards/templates/new_pipeline.py <name> --add <part>

The parts are readme, ingest, transform, export and schedule. Files that already exist are left
alone. Every gap to fill in is marked TODO.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

TEMPLATES = Path(__file__).parent
ROOT = TEMPLATES.parent.parent
PARTS = ["readme", "ingest", "transform", "export", "schedule"]
NAME = re.compile(r"[a-z][a-z0-9]*(_[a-z0-9]+)*")


def files(name: str, part: str) -> dict[str, str]:
    """The path and content of each file in a part, with the pipeline's name filled in."""
    if part == "schedule":
        sources = {f".github/workflows/schedule-{name}.yml": TEMPLATES / "schedule.yml.tmpl"}
    else:
        folder = TEMPLATES / "pipeline" / part
        sources = {
            f"pipelines/{name}/{file.relative_to(folder)}".removesuffix(".tmpl"): file
            for file in sorted(folder.rglob("*.tmpl"))
        }
    return {path: file.read_text().replace("[[name]]", name) for path, file in sources.items()}


def add(name: str, part: str, root: Path = ROOT) -> None:
    for path, content in files(name, part).items():
        file = root / path
        if file.exists():
            print(f"kept     {path}")
            continue
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content)
        print(f"created  {path}{'  (has TODOs)' if 'TODO' in content else ''}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="new_pipeline.py")
    parser.add_argument("name", help="lowercase words joined by single underscores")
    parser.add_argument("--add", choices=PARTS, required=True, help="the part to add")
    args = parser.parse_args(argv)
    if not NAME.fullmatch(args.name) or args.name == "shared":
        parser.error(f"{args.name!r} isn't a valid name. See standards/docs/names.md")
    add(args.name, args.add)


if __name__ == "__main__":
    main()
