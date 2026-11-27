"""Checks for independently reproducible proposal measurements."""
import os

import pytest


def test_latency_summary_uses_nearest_rank_percentiles():
    from benchmark import summarize

    # A mean-only or index-rounded percentile would hide the slowest lookup here.
    assert summarize([50, 10, 40, 20, 30]) == {
        "count": 5, "min": 10, "median": 30, "p95": 50, "max": 50, "mean": 30,
    }
    with pytest.raises(ValueError):
        summarize([])


@pytest.mark.skipif(os.getenv("SPORTCHAIN_LIVE_TEST") != "1", reason="Starts its own disposable Hardhat node")
def test_benchmark_measures_five_models_without_changing_application_data(tmp_path, monkeypatch):
    from benchmark import run_benchmark

    # The harness must ignore application deployment/storage configuration entirely.
    sentinel = tmp_path / "application-deployment.json"
    sentinel.write_text("untouched application deployment")
    monkeypatch.setenv("DEPLOYMENT_FILE", str(sentinel))
    monkeypatch.setenv("DATABASE_URL", "sqlite:///must-not-be-created.db")
    result = run_benchmark(models=5, pairs_per_model=1, lookups=5)
    assert sentinel.read_text() == "untouched application deployment"
    assert result["workload"]["models"] == 5
    assert result["workload"]["pairs"] == 5
    assert result["lookup_ms"]["warm"]["count"] == 5
    assert result["lookup_ms"]["cold_index"]["count"] == 1
    assert result["gas_used"]["registerBatch"]["count"] == 5
    assert result["gas_used"]["registerProduct"]["count"] == 5
    for name in ["deployment", "initiateTransfer", "confirmReceipt", "markSold", "anchorDocument", "recordClaimVerification"]:
        assert result["gas_used"][name]["min"] > 0
    assert result["acceptance"]["completed_sales"] == 5
    assert result["acceptance"]["modified_document_rejected"] is True
