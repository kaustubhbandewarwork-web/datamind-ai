"""
Generate the sample datasets shipped with DataMind AI.

Run:  python scripts/make_samples.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent.parent / "data" / "samples"
OUT.mkdir(parents=True, exist_ok=True)

rng = np.random.default_rng(42)


# --------------------------------------------------------------------------- #
# 1. Sales workbook (two sheets, includes messy values on purpose)
# --------------------------------------------------------------------------- #
CITIES = {
    "North": ["Delhi", "Jaipur", "Lucknow"],
    "South": ["Bengaluru", "Chennai", "Hyderabad"],
    "West": ["Mumbai", "Pune", "Ahmedabad"],
    "East": ["Kolkata", "Patna", "Bhubaneswar"],
}
PRODUCTS = {
    "Electronics": [("Laptop Pro", 85000), ("Wireless Mouse", 1200), ("Monitor 27", 22000)],
    "Furniture": [("Office Chair", 9500), ("Standing Desk", 28000), ("Bookshelf", 7500)],
    "Stationery": [("Notebook Pack", 350), ("Gel Pen Box", 220), ("Marker Set", 480)],
}

rows = []
order_id = 100000
for _ in range(1400):
    order_id += 1
    category = rng.choice(list(PRODUCTS))
    product, price = PRODUCTS[category][rng.integers(0, len(PRODUCTS[category]))]
    region = rng.choice(list(CITIES))
    city = CITIES[region][rng.integers(0, len(CITIES[region]))]
    days_ago = int(rng.integers(0, 900))
    order_date = pd.Timestamp("2023-01-01") + pd.Timedelta(days=days_ago)
    units = int(rng.integers(1, 25))
    discount = float(rng.choice([0, 0, 0, 0.05, 0.1, 0.15]))
    revenue = round(units * price * (1 - discount), 2)
    cost = round(revenue * float(rng.uniform(0.55, 0.8)), 2)
    profit = round(revenue - cost, 2)
    rows.append(
        {
            "order_id": order_id,
            "order_date": order_date,
            "region": region,
            "city": city,
            "category": category,
            "product": product,
            "units": units,
            "unit_price": price,
            "discount_pct": round(discount * 100, 1),
            "revenue": revenue,
            "cost": cost,
            "profit": profit,
            "sales_rep": rng.choice(["Aarav", "Diya", "Kabir", "Meera", "Rohan", "Sara"]),
        }
    )

sales = pd.DataFrame(rows)

# introduce a few realistic data quality problems
missing_idx = rng.choice(sales.index, size=37, replace=False)
sales.loc[missing_idx, "sales_rep"] = np.nan
sales.loc[rng.choice(sales.index, size=12, replace=False), "discount_pct"] = np.nan
sales = pd.concat([sales, sales.sample(15, random_state=7)], ignore_index=True)  # duplicates

# a "revenue" column with currency text in a few rows (tests type coercion)
sales["revenue"] = sales["revenue"].astype(object)

targets = pd.DataFrame(
    {
        "region": list(CITIES),
        "annual_target": [4200000, 5100000, 4800000, 2900000],
        "achieved": [4100000, 5300000, 4600000, 2400000],
        "year": [2025, 2025, 2025, 2025],
    }
)

with pd.ExcelWriter(OUT / "sales_data.xlsx", engine="openpyxl") as writer:
    sales.to_excel(writer, sheet_name="Sales", index=False)
    targets.to_excel(writer, sheet_name="Targets", index=False)

# --------------------------------------------------------------------------- #
# 2. HR dataset
# --------------------------------------------------------------------------- #
DEPARTMENTS = {
    "IT": 95000,
    "HR": 62000,
    "Sales": 71000,
    "Finance": 88000,
    "Operations": 68000,
    "Marketing": 66000,
}
FIRST = ["Aarav", "Vivaan", "Aditya", "Ananya", "Diya", "Ishaan", "Kavya", "Meera", "Naman", "Priya",
         "Rohan", "Sara", "Tanya", "Uday", "Ved", "Yash", "Zoya", "Neha", "Arjun", "Kiran"]

hr_rows = []
for idx in range(320):
    dept = rng.choice(list(DEPARTMENTS))
    base = DEPARTMENTS[dept]
    gender = rng.choice(["Male", "Female"], p=[0.55, 0.45])
    age = int(rng.integers(22, 58))
    experience = max(0, age - int(rng.integers(21, 25)))
    salary = int(base * float(rng.uniform(0.7, 1.6)))
    hire_date = pd.Timestamp("2015-01-01") + pd.Timedelta(days=int(rng.integers(0, 3600)))
    performance = round(float(np.clip(rng.normal(3.6, 0.7), 1, 5)), 1)
    attrition = "Yes" if rng.random() < 0.18 else "No"
    hr_rows.append(
        {
            "employee_id": f"EMP{1000 + idx}",
            "name": f"{rng.choice(FIRST)} {rng.choice(['Sharma', 'Verma', 'Patel', 'Nair', 'Reddy', 'Singh'])}",
            "department": dept,
            "gender": gender,
            "age": age,
            "experience_years": experience,
            "salary": salary,
            "hire_date": hire_date,
            "performance_score": performance,
            "attrition": attrition,
        }
    )

hr = pd.DataFrame(hr_rows)
hr.loc[rng.choice(hr.index, size=18, replace=False), "performance_score"] = np.nan
hr.loc[rng.choice(hr.index, size=9, replace=False), "salary"] = 250000  # outliers
hr.to_csv(OUT / "hr_data.csv", index=False)

# --------------------------------------------------------------------------- #
# 3. Customers dataset (JSON)
# --------------------------------------------------------------------------- #
SEGMENTS = ["Retail", "Wholesale", "Enterprise"]
cust_rows = []
for idx in range(600):
    cust_rows.append(
        {
            "customer_id": f"C{2000 + idx}",
            "name": f"Customer {idx + 1}",
            "city": rng.choice(sum(CITIES.values(), [])),
            "age": int(rng.integers(18, 70)),
            "gender": rng.choice(["Male", "Female", "Other"], p=[0.5, 0.45, 0.05]),
            "segment": rng.choice(SEGMENTS),
            "purchases": int(rng.integers(1, 40)),
            "total_spend": round(float(rng.gamma(2.2, 18000)), 2),
            "signup_date": (pd.Timestamp("2022-01-01") + pd.Timedelta(days=int(rng.integers(0, 1000)))).strftime("%Y-%m-%d"),
            "churned": bool(rng.random() < 0.22),
        }
    )

customers = pd.DataFrame(cust_rows)
customers.to_json(OUT / "customers.json", orient="records", indent=2, force_ascii=False)

# --------------------------------------------------------------------------- #
# 4. A small text document for the document pipeline
# --------------------------------------------------------------------------- #
report_text = """Quarterly Business Review - FY2025
=====================================

Overview
--------
The company closed FY2025 with a total revenue of 48.2 million, which is a
12 percent increase over the previous year. Growth was driven mainly by the
South region, which added 6.1 million in new revenue.

Regional performance
--------------------
North region revenue reached 12.4 million against a target of 13.0 million.
South region exceeded its target of 15.0 million by delivering 16.8 million.
West region delivered 14.1 million against a target of 14.5 million.
East region remained the weakest area at 4.9 million versus a target of 5.7 million.

Operational concerns
--------------------
Staff attrition in the East region reached 24 percent, well above the company
average of 18 percent. Delivery delays increased by 9 percent compared with FY2024.

Recommendations
---------------
1. Invest in the East region sales team and review compensation.
2. Expand the South region model to other regions.
3. Reduce delivery delays by renegotiating supplier contracts.

Note: the numbers above are illustrative sample content for testing document
analysis inside DataMind AI.
"""
(OUT / "quarterly_report.txt").write_text(report_text, encoding="utf-8")

print("created:")
for path in sorted(OUT.glob("*")):
    print(f"  {path.name:24} {path.stat().st_size / 1024:8.1f} KB")
