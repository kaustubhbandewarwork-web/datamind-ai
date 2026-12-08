"""Tests for file parsing and validation."""
from __future__ import annotations

import json

import pandas as pd
import pytest

from config import SETTINGS
from core.file_handler import (
    FileParseError,
    FileValidationError,
    load_upload,
    sanitize_columns,
    validate_upload,
)


def test_validate_upload_accepts_csv():
    validate_upload("data.csv", 1024)


def test_validate_upload_rejects_unsupported_extension():
    with pytest.raises(FileValidationError):
        validate_upload("malware.exe", 1024)


def test_validate_upload_rejects_empty_file():
    with pytest.raises(FileValidationError):
        validate_upload("data.csv", 0)


def test_validate_upload_rejects_oversized_file():
    too_big = (SETTINGS.max_file_size_mb + 1) * 1024 * 1024
    with pytest.raises(FileValidationError):
        validate_upload("data.csv", too_big)


def test_load_csv_returns_table():
    data = b"region,sales\nNorth,100\nSouth,250\nEast,175\n"
    loaded = load_upload(data, "simple.csv")
    assert len(loaded.sources) == 1
    source = loaded.sources[0]
    assert source.kind == "table"
    assert source.rows == 3
    assert "sales" in source.df.columns
    assert source.df["sales"].sum() == 525


def test_load_json_records():
    payload = json.dumps(
        [{"name": "A", "score": 10}, {"name": "B", "score": 20}]
    ).encode("utf-8")
    loaded = load_upload(payload, "scores.json")
    assert loaded.tables
    frame = loaded.tables[0].df
    assert len(frame) == 2
    assert frame["score"].sum() == 30


def test_load_multi_sheet_excel(tmp_path):
    path = tmp_path / "book.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        pd.DataFrame({"a": [1, 2]}).to_excel(writer, sheet_name="First", index=False)
        pd.DataFrame({"b": [3, 4]}).to_excel(writer, sheet_name="Second", index=False)
    loaded = load_upload(path.read_bytes(), "book.xlsx")
    assert len(loaded.tables) == 2
    names = {source.sheet for source in loaded.tables}
    assert names == {"First", "Second"}


def test_load_text_document():
    text = b"Quarterly report\n\nRevenue grew by 12 percent this year.\n\nMore detail follows."
    loaded = load_upload(text, "report.txt")
    assert loaded.sources
    assert any(source.kind == "document" for source in loaded.sources)


def test_corrupt_excel_raises_parse_error():
    with pytest.raises(FileParseError):
        load_upload(b"this is not a workbook", "broken.xlsx")


def test_sanitize_columns_is_unique_and_clean():
    columns = sanitize_columns([" Sales ", "Sales", "", "Total\nAmount", "Total Amount"])
    assert len(columns) == len(set(columns))
    assert all(columns)
    assert columns[0] == "Sales"
