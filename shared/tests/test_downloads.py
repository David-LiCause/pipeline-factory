"""The size limit on downloads and ZIPs."""

import io
import struct
import zipfile
from itertools import repeat
from types import SimpleNamespace

import pytest

from shared.ingest import downloads


def response(chunks, **headers):
    return SimpleNamespace(headers=headers, iter_content=lambda chunk_size: chunks)


def make_zip(**files):
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in files.items():
            archive.writestr(f"{name}.csv", text)
    return content.getvalue()


def test_a_file_at_the_limit_is_saved():
    file = io.BytesIO()
    downloads.save(response([b"abc", b"de"], **{"content-length": "5"}), file, "a file", 5)
    assert file.getvalue() == b"abcde"


def test_a_stated_size_over_the_limit_downloads_nothing():
    def read(chunk_size):
        raise AssertionError("it started the download")

    large = SimpleNamespace(
        headers={"content-length": str(7 * downloads.GIB + 1)}, iter_content=read
    )
    with pytest.raises(downloads.TooLarge) as error:
        downloads.save(large, io.BytesIO(), "https://example.com/trials.csv")
    assert str(error.value) == (
        "Stopped downloading https://example.com/trials.csv, because it's over the size limit.\n"
        "  Size: 7.00 GiB\n"
        "  Limit: 5.00 GiB\n"
        "  To allow more: in this pipeline's ingest/pipeline.py, raise the max_bytes that "
        "downloads.save() gets, for example to 10 * downloads.GIB. If it isn't given one, "
        "add max_bytes=10 * downloads.GIB.\n"
        "  First check that the machine has room. GitHub's have 16 GB of memory and 14 GB of disk."
    )


@pytest.mark.parametrize("headers", [{}, {"content-length": "1"}])
def test_it_stops_at_the_limit_if_the_stated_size_is_missing_or_wrong(headers):
    file = io.BytesIO()
    with pytest.raises(downloads.TooLarge, match="Size: unknown"):
        downloads.save(response(repeat(b"abc"), **headers), file, "a file", 7)
    assert file.getvalue() == b"abcabc"


def test_only_matching_files_are_unpacked():
    content = make_zip(a="1", b="2")
    assert downloads.unzip(content, "x.zip", "*.csv", 2) == {"a.csv": b"1", "b.csv": b"2"}
    assert downloads.unzip(content, "x.zip", "b.csv", 1) == {"b.csv": b"2"}


def test_a_small_zip_that_unpacks_to_a_lot_stops():
    content = make_zip(a="0" * 50_000, b="0" * 50_000)
    assert len(content) < 1_000
    with pytest.raises(downloads.TooLarge, match=r"unpacking \*.csv from x.zip") as error:
        downloads.unzip(content, "x.zip", "*.csv", 99_999)
    assert "downloads.unzip()" in str(error.value)


def test_a_zip_that_states_too_small_a_size_fails():
    content = make_zip(a="0" * 50_000)
    wrong = content.replace(struct.pack("<L", 50_000), struct.pack("<L", 10))
    assert wrong != content
    with pytest.raises(zipfile.BadZipFile):
        downloads.unzip(wrong, "x.zip", "*.csv", 1_000)
