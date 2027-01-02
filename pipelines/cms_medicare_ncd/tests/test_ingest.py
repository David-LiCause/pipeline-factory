import io
import zipfile
from datetime import date, datetime

import pytest
import requests

from pipelines.cms_medicare_ncd.ingest import pipeline as cms
from shared.ingest import downloads, raw_files
from shared.settings import Run

HTML = '<p>Covered, with "limits"</p>\n<ul>\r\n<li>One</li></ul>'
CSVS = {
    "ncd_trkg": "NCD_id,NCD_vrsn_num,NCD_mnl_sect,itm_srvc_desc,"
    "last_updt_tmstmp,last_clrnc_tmstmp\n"
    '1,3,310.1,"' + HTML.replace('"', '""') + '",2026-01-02 03:04:05,2026-01-01 00:00:00\n'
    "2,1,20.10,Plain,2025-01-01 00:00:00,2026-02-01 00:00:00.120000\n",
    "ncd_trkg_bnft_xref": "NCD_id,NCD_vrsn_num,bnft_ctgry_cd\n1,3,1\n1,3,2\n",
    "ncd_bnft_ctgry_ref": "bnft_ctgry_cd,bnft_ctgry_desc\n1,Drugs\n2,Devices\n",
    "ncd_pblctn_ref": "pblctn_cd,pblctn_num,pblctn_title\n1,6,Manual\n",
}


def make_download(csvs, readme="v1"):
    inner, outer = io.BytesIO(), io.BytesIO()
    with zipfile.ZipFile(inner, "w") as z:
        for name, text in csvs.items():
            z.writestr(f"{name}.csv", text)
    with zipfile.ZipFile(outer, "w") as z:
        z.writestr("readme_first.txt", readme)
        z.writestr("ncd_csv.zip", inner.getvalue())
    return outer.getvalue()


@pytest.fixture
def cms_run(local, monkeypatch):
    saved = []
    monkeypatch.setattr(cms, "MIN_ROWS", dict.fromkeys(cms.MIN_ROWS, 1))
    monkeypatch.setattr(
        raw_files, "save_raw", lambda run, filename, content: saved.append(filename)
    )

    def go(csvs=CSVS, readme="v1", **options):
        monkeypatch.setattr(cms, "download", lambda: make_download(csvs, readme))
        cms.run(Run(cms.NAME, **options))
        return local

    go.saved = saved
    return go


def test_html_and_line_breaks_survive(cms_run):
    query = cms_run()
    rows = query("select ncd_mnl_sect, itm_srvc_desc from src__ncd_trkg order by ncd_id")
    # Still text: as a number, section 20.10 would turn into 20.1.
    assert rows == [("310.1", HTML), ("20.10", "Plain")]


def test_unchanged_csvs_are_skipped_even_if_the_zip_changed(cms_run, capsys):
    cms_run()
    query = cms_run(readme="v2")
    assert "Nothing to do" in capsys.readouterr().out
    assert len(cms_run.saved) == 1
    assert query("select count(*) from src__ncd_trkg_bnft_xref") == [(2,)]


def test_changed_csvs_replace_the_old_rows(cms_run):
    cms_run()
    query = cms_run(CSVS | {"ncd_pblctn_ref": "pblctn_cd,pblctn_num,pblctn_title\n9,9,New\n"})
    assert query("select pblctn_cd from src__ncd_pblctn_ref") == [("9",)]
    assert query("select count(*) from src__ncd_trkg") == [(2,)]


def test_full_reloads_without_duplicates(cms_run):
    cms_run()
    query = cms_run(full=True)
    assert len(cms_run.saved) == 2
    assert query("select count(*) from src__ncd_trkg") == [(2,)]


def test_a_missing_or_empty_csv_fails(cms_run):
    with pytest.raises(ValueError, match=r"missing \['ncd_trkg'\]"):
        cms_run({k: v for k, v in CSVS.items() if k != "ncd_trkg"})
    with pytest.raises(Exception, match="src__ncd_trkg_bnft_xref has 0 rows"):
        cms_run(CSVS | {"ncd_trkg_bnft_xref": "NCD_id,NCD_vrsn_num,bnft_ctgry_cd\n"})


def test_a_new_csv_is_reported_but_not_loaded(cms_run, capsys):
    query = cms_run(CSVS | {"ncd_extra": "a\n1\n"})
    assert "ncd_extra" in capsys.readouterr().out
    tables = query("select table_name from information_schema.tables where table_name like 'src%'")
    assert {name for (name,) in tables} == cms.MIN_ROWS.keys()


def test_too_few_policies_keep_the_old_ones(cms_run, monkeypatch):
    query = cms_run()
    monkeypatch.setattr(cms, "MIN_ROWS", cms.MIN_ROWS | {"src__ncd_trkg": 2})
    one_policy = CSVS | {"ncd_trkg": CSVS["ncd_trkg"].partition("\n2,1,")[0]}
    for full in (False, True):
        with pytest.raises(
            Exception, match="src__ncd_trkg has 1 rows, fewer than the minimum of 2"
        ):
            cms_run(one_policy, full=full)
        assert query("select count(*) from src__ncd_trkg") == [(2,)]


def test_the_minimum_is_300_policies():
    assert cms.MIN_ROWS["src__ncd_trkg"] == 300


def test_last_updated_is_the_later_of_the_two_timestamps():
    assert cms.last_updated(CSVS["ncd_trkg"]) == datetime(2026, 2, 1, 0, 0, 0, 120000)


@pytest.mark.parametrize(("today", "warns"), [("2026-05-02", False), ("2026-05-03", True)])
def test_warns_when_cms_has_published_nothing_for_90_days(
    cms_run, monkeypatch, capsys, today, warns
):
    monkeypatch.setattr(cms, "today", lambda: date.fromisoformat(today))
    cms_run()
    cms_run()  # only an unchanged download can be out of date
    assert ("Warning: CMS last updated a policy on 2026-02-01" in capsys.readouterr().out) == warns


def test_it_reads_the_download_in_parts_up_to_the_limit(monkeypatch):
    def send(adapter, request, **options):
        assert options["stream"]
        response = requests.Response()
        response.request, response.url, response.status_code = request, request.url, 200
        response.raw = io.BytesIO(b"x" * 100)
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    assert cms.download() == b"x" * 100
    monkeypatch.setattr(cms, "MAX_BYTES", 99)
    with pytest.raises(downloads.TooLarge, match="downloading https://downloads.cms.gov/.*ncd.zip"):
        cms.download()


def test_csvs_over_the_limit_once_unpacked_keep_the_old_rows(cms_run, monkeypatch):
    query = cms_run()
    monkeypatch.setattr(cms, "MAX_BYTES", len(make_download(CSVS)))
    extra = CSVS | {"ncd_extra": "x" * 1_000}  # too large, though no larger than a real text
    with pytest.raises(downloads.TooLarge, match="unpacking"):
        cms_run(extra)
    assert query("select count(*) from src__ncd_trkg") == [(2,)]
