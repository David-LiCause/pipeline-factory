"""Downloads and unpacks files, and stops at a size limit before they fill the machine."""

from __future__ import annotations

import io
import math
import zipfile
from fnmatch import fnmatch
from typing import BinaryIO

from dlt.sources.helpers.requests import Response

GIB = 1024**3
# The default. GitHub's machines have 16 GB of memory and 14 GB of disk, and saving an original file
# reads all of it into memory. To allow more for one download, pass it a larger max_bytes.
MAX_BYTES = 5 * GIB
CHUNK_BYTES = 8 * 1024**2


class TooLarge(Exception):
    """A download is over its size limit. The message says what to change."""


def too_large(action: str, stated: int | None, call: str, max_bytes: int) -> TooLarge:
    size = f"{stated / GIB:,.2f} GiB" if stated else "unknown, because the source didn't say"
    enough = math.ceil(max(stated or 0, 2 * max_bytes) / GIB)
    return TooLarge(
        f"Stopped {action}, because it's over the size limit.\n"
        f"  Size: {size}\n"
        f"  Limit: {max_bytes / GIB:,.2f} GiB\n"
        f"  To allow more: in this pipeline's ingest/pipeline.py, raise the max_bytes that "
        f"downloads.{call}() gets, for example to {enough} * downloads.GIB. If it isn't given one, "
        f"add max_bytes={enough} * downloads.GIB.\n"
        f"  First check that the machine has room. GitHub's have 16 GB of memory and 14 GB of disk."
    )


def save(response: Response, file: BinaryIO, name: str, max_bytes: int = MAX_BYTES) -> None:
    """Write a download to a file, in parts. Get the response with stream=True.

    The name is only for the error, so leave out any login that the address has.
    """
    action = f"downloading {name}"
    stated = int(response.headers.get("content-length") or 0)
    if stated > max_bytes:
        raise too_large(action, stated, "save", max_bytes)
    size = 0
    for chunk in response.iter_content(chunk_size=CHUNK_BYTES):
        size += len(chunk)
        if size > max_bytes:  # the source stated no size, or one that's too small
            raise too_large(action, None, "save", max_bytes)
        file.write(chunk)


def unzip(content: bytes, name: str, pattern: str, max_bytes: int = MAX_BYTES) -> dict[str, bytes]:
    """The files in a ZIP that match a pattern, such as "*.csv". The limit is for their total."""
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        entries = [entry for entry in archive.infolist() if fnmatch(entry.filename, pattern)]
        stated = sum(entry.file_size for entry in entries)
        if stated > max_bytes:
            raise too_large(f"unpacking {pattern} from {name}", stated, "unzip", max_bytes)
        return {entry.filename: read_entry(archive, entry) for entry in entries}


def read_entry(archive: zipfile.ZipFile, entry: zipfile.ZipInfo) -> bytes:
    """Read in parts, because Python then stops at the stated size, and fails if there's more."""
    with archive.open(entry) as file:
        return b"".join(iter(lambda: file.read(CHUNK_BYTES), b""))
