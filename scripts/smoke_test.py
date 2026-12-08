"""End-to-end smoke test of the DataMind AI backend."""
from __future__ import annotations

import sys
import traceback
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.agent import DataAgent, LocalPlanner  # noqa: E402
from core.data_processor import build_dataset, dataset_overview, quality_report  # noqa: E402
from core.file_handler import load_upload  # noqa: E402
from core.insight_engine import generate_insights, summarize_dataset  # noqa: E402
from core.registry import DataRegistry, compare_datasets, join_datasets  # noqa: E402
from dashboard.dashboard_generator import build_dashboard  # noqa: E402
from dashboard.chart_generator import build_chart, recommend_charts  # noqa: E402
from reports.report_generator import build_report  # noqa: E402

SAMPLES = ROOT / "data" / "samples"
registry = DataRegistry()
failures: list[str] = []


def check(label: str, fn):
    try:
        result = fn()
        print(f"  OK   {label}")
        return result
    except Exception as exc:  # noqa: BLE001
        print(f"  FAIL {label}: {exc.__class__.__name__}: {exc}")
        traceback.print_exc(limit=3)
        failures.append(label)
        return None


print("=" * 70)
print("1) FILE PARSING")
print("=" * 70)
for name in ["sales_data.xlsx", "hr_data.csv", "customers.json", "quarterly_report.txt"]:
    data = (SAMPLES / name).read_bytes()

    def _load(n=name, d=data):
        loaded = load_upload(d, n)
        for source in loaded.sources:
            if getattr(source, "kind", "") == "table":
                registry.add(
                    build_dataset(source.df, source.name, source.filename, source.sheet, source.warnings)
                )
            elif getattr(source, "text", None):
                registry.add(
                    build_dataset(
                        pd.DataFrame(),
                        source.name,
                        source.filename,
                        warnings=source.warnings,
                        source_kind="document",
                        document_text=source.text,
                    )
                )
        return loaded

    check(f"parse {name}", _load)

print()
print("=" * 70)
print("2) DATASET OVERVIEW")
print("=" * 70)
for ds in registry.tables():
    print(f"\n  {ds.name}: {ds.rows:,} rows x {ds.columns} cols")
    print(f"    numeric={ds.numeric_columns}")
    print(f"    dates={ds.datetime_columns}")
    print(f"    cats={ds.categorical_columns[:6]}")
    print(f"    conversions={ds.conversions}")
    q = quality_report(ds)
    print(f"    quality={q['score']} issues={[i['issue'] for i in q['issues']]}")

print()
print("=" * 70)
print("3) INSIGHTS")
print("=" * 70)
sales_ds = [d for d in registry.tables() if "Sales" in d.name][0]
registry.set_active(sales_ds.id)
insights = check("generate sales insights", lambda: generate_insights(sales_ds))
if insights:
    for item in insights[:6]:
        print(f"  [{item['priority']}] {item['title']}: {item['fact'][:100]}")
print()
print("  summary:", summarize_dataset(sales_ds)[:400])

print()
print("=" * 70)
print("4) LOCAL PLANNER Q&A")
print("=" * 70)
planner = LocalPlanner(registry)
questions = [
    "What is the total revenue?",
    "Which city has the highest revenue?",
    "Show top 10 products",
    "Which region has the lowest profit?",
    "What is the average profit?",
    "Monthly trend of revenue",
    "How many missing values?",
    "Are there duplicates?",
    "Find records with revenue above 100000",
    "Explain this dataset",
    "Is revenue correlated with profit?",
    "kitne rows hain",
    "What is the total revenue by region?",
    "Which region has the highest revenue by category?",
]
for q in questions:
    result = planner.run(q)
    status = "OK  " if result.ok else "ERR "
    first_line = (result.answer.splitlines() or [""])[0][:110]
    print(f"  {status} {q!r}")
    print(f"        -> {first_line}")

print()
print("=" * 70)
print("5) DASHBOARD + CHARTS")
print("=" * 70)
dash = check("build dashboard", lambda: build_dashboard(sales_ds))
if dash:
    for kpi in dash["kpis"]:
        print(f"  KPI  {kpi['label']}: {kpi['value']}")
    for spec in dash["charts"]:
        def _fig(s=spec):
            return build_chart(sales_ds, s)

        check(f"chart {spec['type']} ({spec['title']})", _fig)

print()
print("=" * 70)
print("6) REPORTS")
print("=" * 70)
for fmt in ["pdf", "excel", "csv"]:
    def _report(f=fmt):
        data, filename, mime = build_report(sales_ds, f, insights)
        assert len(data) > 1000, f"report too small: {len(data)}"
        return f"{filename} ({len(data) / 1024:.1f} KB, {mime})"

    check(f"{fmt} report", _report)

print()
print("=" * 70)
print("7) MULTI DATASET")
print("=" * 70)
hr_ds = [d for d in registry.tables() if "hr_data" in d.name][0]
cust_ds = [d for d in registry.tables() if "customers" in d.name][0]
check("compare datasets", lambda: compare_datasets(sales_ds, sales_ds, "region", "revenue"))
_sub = build_dataset(sales_ds.df.head(100), "sales_subset", "subset.xlsx")
check(
    "join datasets",
    lambda: join_datasets(sales_ds, _sub, "region", "region", "inner").rows,
)
registry.set_active(hr_ds.id)
for q in ["average salary", "Which department has the lowest salary?", "Show female employees department-wise", "attrition count"]:
    result = planner.run(q)
    print(f"  {'OK  ' if result.ok else 'ERR '} {q!r} -> {(result.answer.splitlines() or [''])[0][:100]}")
registry.set_active(cust_ds.id)
for q in ["total total_spend", "Which city has the highest total_spend?", "top 5 segments"]:
    result = planner.run(q)
    print(f"  {'OK  ' if result.ok else 'ERR '} {q!r} -> {(result.answer.splitlines() or [''])[0][:100]}")

print()
print("=" * 70)
print("8) AGENT (local mode)")
print("=" * 70)
registry.set_active(sales_ds.id)
agent = DataAgent(registry)
res = agent.ask("What is the total revenue by region?")
print(f"  mode={res.mode} ok={res.ok}")
print("  " + "\n  ".join(res.answer.splitlines()[:8]))

print()
print("=" * 70)
if failures:
    print(f"FAILURES ({len(failures)}): {failures}")
    sys.exit(1)
print("ALL SMOKE TESTS PASSED")
