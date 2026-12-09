"""Tests for the admin PIN gate."""
from __future__ import annotations

from components.auth import PIN_ENV, get_admin_pin, verify_pin


def test_verify_pin_accepts_exact_match():
    assert verify_pin("482613", "482613")


def test_verify_pin_trims_surrounding_space():
    assert verify_pin("  482613  ", "482613")


def test_verify_pin_rejects_wrong_value():
    assert not verify_pin("482614", "482613")


def test_verify_pin_rejects_empty_expected():
    assert not verify_pin("", "")


def test_verify_pin_rejects_empty_input():
    assert not verify_pin("", "482613")


def test_get_admin_pin_reads_environment(monkeypatch):
    monkeypatch.setenv(PIN_ENV, " 998877 ")
    assert get_admin_pin() == "998877"


def test_get_admin_pin_is_empty_when_unset(monkeypatch):
    monkeypatch.delenv(PIN_ENV, raising=False)
    # No secrets file is present in the test environment, so the gate stays off.
    assert get_admin_pin() == ""
