from shared.settings import Run


def test_dev_and_prd_names_never_mix():
    dev, prd = Run("trials"), Run("trials", env="prd")
    assert (dev.dataset, prd.dataset) == ("trials__dev", "trials__prd")
    assert (dev.export_name, prd.export_name) == ("trials__export__dev", "trials__export__prd")
    names = {dev.pipeline_name, prd.pipeline_name, Run("trials", limit=1).pipeline_name}
    assert names == {"trials__dev", "trials__prd", "trials__limit"}


def test_bucket_folders(monkeypatch):
    monkeypatch.setenv("GCP_BUCKET", "bucket")
    assert Run("trials").bucket_url("ingest/raw") == "gs://bucket/trials/dev/ingest/raw"
    assert Run("trials", env="prd").bucket_url("") == "gs://bucket/trials/prd"
