"""Tests for large-file planning and partial-load reporting."""
from __future__ import annotations

import pandas as pd
import pytest

from core import file_handler
from core.data_processor import build_dataset
from core.file_handler import (
    FileValidationError,
    capacity_summary,
    check_memory_budget,
    estimate_peak_memory_mb,
    load_upload,
)


def test_estimate_scales_with_file_size():
    small = estimate_peak_memory_mb(1 * 1024 * 1024, ".csv")
    large = estimate_peak_memory_mb(50 * 1024 * 1024, ".csv")
    assert small > 0
    assert large > small


def test_excel_estimate_is_higher_than_csv():
    size = 10 * 1024 * 1024
    assert estimate_peak_memory_mb(size, ".xlsx") > estimate_peak_memory_mb(size, ".csv")


def test_capacity_summary_shape():
    summary = capacity_summary()
    assert summary["file_limit_mb"] > 0
    assert summary["max_rows"] > 0
    assert ".csv" in summary["safe_mb"]
    assert all(value <= summary["file_limit_mb"] for value in summary["safe_mb"].values())


def test_memory_budget_rejects_file_that_cannot_fit(monkeypatch):
    monkeypatch.setattr(file_handler, "available_memory_mb", lambda: 300.0)
    with pytest.raises(FileValidationError) as excinfo:
        check_memory_budget("huge.csv", 100 * 1024 * 1024)
    assert "RAM" in str(excinfo.value)


def test_memory_budget_allows_small_file(monkeypatch):
    monkeypatch.setattr(file_handler, "available_memory_mb", lambda: 4096.0)
    check_memory_budget("small.csv", 1 * 1024 * 1024)
    check_memory_budget("book.xlsx", 1 * 1024 * 1024)


def test_unknown_memory_disables_the_guard(monkeypatch):
    monkeypatch.setattr(file_handler, "available_memory_mb", lambda: None)
    check_memory_budget("anything.csv", 200 * 1024 * 1024)


def test_csv_beyond_row_limit_is_marked_partial(monkeypatch):
    monkeypatch.setattr(file_handler, "MAX_ROWS", 5)
    rows = "\n".join(f"{i},{i * 2}" for i in range(1, 11))
    data = f"n,double\n{rows}\n".encode("utf-8")
    loaded = load_upload(data, "big.csv")
    source = loaded.tables[0]
    assert source.truncated is True
    assert source.rows == 5
    assert any("Partial analysis" in warning for warning in source.warnings)
    # The kept rows are still exact - 1+2+3+4+5
    assert source.df["n"].sum() == 15


def test_small_csv_is_not_marked_partial():
    data = b"n,double\n1,2\n2,4\n3,6\n"
    loaded = load_upload(data, "small.csv")
    source = loaded.tables[0]
    assert source.truncated is False
    assert source.rows == 3


def test_dataset_exposes_truncated_flag():
    ds = build_dataset(pd.DataFrame({"a": [1, 2]}), "t", "t.csv", truncated=True)
    assert ds.truncated is True
    plain = build_dataset(pd.DataFrame({"a": [1, 2]}), "t2", "t2.csv")
    assert plain.truncated is False
