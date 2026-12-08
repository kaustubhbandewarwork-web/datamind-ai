"""Tests for the agent and the deterministic local planner."""
from __future__ import annotations

import pandas as pd
import pytest

from core.agent import DataAgent, LocalPlanner
from core.data_processor import build_dataset
from core.registry import DataRegistry


@pytest.fixture()
def registry():
    frame = pd.DataFrame(
        {
            "region": ["North", "South", "North", "East", "South", "North"],
            "product": ["A", "B", "A", "C", "B", "C"],
            "sales": [100.0, 200.0, 150.0, 50.0, 300.0, 120.0],
            "profit": [10.0, 40.0, 15.0, 5.0, 60.0, 12.0],
            "date": pd.to_datetime(
                ["2024-01-05", "2024-01-20", "2024-02-10", "2024-02-15", "2024-03-01", "2024-03-20"]
            ),
        }
    )
    reg = DataRegistry()
    reg.add(build_dataset(frame, "sales", "sales.csv"))
    return reg


@pytest.fixture()
def planner(registry):
    return LocalPlanner(registry)


def test_total(planner):
    result = planner.run("What is the total sales?")
    assert result.ok
    assert "920" in result.answer


def test_average(planner):
    result = planner.run("What is the average profit?")
    assert result.ok
    assert "23.67" in result.answer or "23.66" in result.answer


def test_highest_by_group(planner):
    result = planner.run("Which region has the highest sales?")
    assert result.ok
    assert "South" in result.answer


def test_lowest_by_group(planner):
    result = planner.run("Which region has the lowest sales?")
    assert result.ok
    assert "East" in result.answer


def test_top_n_products(planner):
    result = planner.run("Show top 2 products by sales")
    assert result.ok
    assert "A" in result.answer or "B" in result.answer


def test_group_by(planner):
    result = planner.run("What is the total sales by region?")
    assert result.ok
    assert "North" in result.answer and "South" in result.answer


def test_trend(planner):
    result = planner.run("Monthly trend of sales")
    assert result.ok
    assert "Trend" in result.answer or "trend" in result.answer


def test_missing_values(planner):
    result = planner.run("How many missing values are there?")
    assert result.ok
    assert "Missing" in result.answer or "missing" in result.answer


def test_duplicates(planner):
    result = planner.run("Are there duplicate rows?")
    assert result.ok
    assert "Duplicate" in result.answer or "duplicate" in result.answer


def test_correlation(planner):
    result = planner.run("Is sales correlated with profit?")
    assert result.ok
    assert "correlation" in result.answer.lower()


def test_filter(planner):
    result = planner.run("Find records where sales above 150")
    assert result.ok
    assert "2" in result.answer


def test_summary(planner):
    result = planner.run("Explain this dataset")
    assert result.ok
    assert "sales" in result.answer.lower()


def test_hinglish_row_count(planner):
    result = planner.run("kitne rows hain?")
    assert result.ok
    assert "6" in result.answer


def test_hinglish_ranking_is_localized(planner):
    result = planner.run("sabse zyada sales kis region ka hai?")
    assert result.ok
    assert "South" in result.answer
    assert "Jawab" in result.answer or "Ganana" in result.answer


def test_english_stays_english(planner):
    result = planner.run("Which region has the highest sales?")
    assert result.ok
    assert "Jawab" not in result.answer
    assert "Ganana" not in result.answer


def test_help(planner):
    result = planner.run("What can you do?")
    assert result.ok
    assert "local analysis mode" in result.answer.lower()


def test_empty_question(registry):
    agent = DataAgent(registry)
    result = agent.ask("")
    assert not result.ok


def test_agent_local_mode(registry):
    agent = DataAgent(registry)
    result = agent.ask("What is the total sales by region?")
    assert result.mode == "local"
    assert result.ok
    assert "370" in result.answer and "500" in result.answer
    assert result.dataset == "sales"


def test_agent_unknown_column_is_reported(planner):
    result = planner.run("What is the total nonexistent_metric?")
    # Must never crash - either a clear answer or a helpful error.
    assert result.answer
