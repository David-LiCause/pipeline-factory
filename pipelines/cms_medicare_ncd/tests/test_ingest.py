import io
import zipfile

import pytest

from pipelines.cms_medicare_ncd.ingest import pipeline as cms
from shared.ingest import raw_files
from shared.settings import Run

HTML = '<p>Covered, with "limits"</p>\n<ul>\r\n<li>One</li></ul>'
CSVS = {
    "ncd_trkg": "NCD_id,NCD_vrsn_num,NCD_mnl_sect,itm_srvc_desc\n"
    '1,3,310.1,"' + HTML.replace('"', '""') + '"\n2,1,20.10,Plain\n',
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
    with pytest.raises(ValueError, match="Expected the CSVs"):
        cms_run({k: v for k, v in CSVS.items() if k != "ncd_trkg"})
    with pytest.raises(Exception, match="has no rows"):
        cms_run(CSVS | {"ncd_trkg": "NCD_id,NCD_vrsn_num\n"})
