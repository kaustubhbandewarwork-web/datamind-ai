# 🧠 DataMind AI — Your Intelligent Data Analyst

**🌐 Live app: <https://datamind-ai-kaustubh.onrender.com>** — free tier, first load after idle can take ~50 s.

Upload almost any data file and get an instant analyst: automatic profiling, data-quality
checks, statistics, ranked insights, interactive charts, a natural-language chat analyst and
exportable PDF / Excel / CSV reports.

It works **without any API key** (deterministic local engine) and gets better with a free
Groq / OpenAI / Gemini key for conversational explanations.

---

## ✨ Features

| Area | What you get |
| --- | --- |
| **Files** | `.csv`, `.tsv`, `.xlsx`, `.xls`, `.xlsm`, `.json`, `.txt`, `.pdf`, `.docx` |
| **Excel** | Every sheet is loaded as a separate dataset |
| **Auto analysis** | Column type detection, missing values, duplicates, outliers, quality score |
| **Statistics** | Sum / mean / median / std / min / max / quartiles and distributions |
| **Insights** | Rankings, trends, concentration, correlations, anomalies — each with the exact calculation |
| **Chat** | English, Hindi and Hinglish questions, answered from real calculations |
| **Dashboard** | Auto KPIs + bar / line / area / pie / donut / histogram / scatter / heatmap / box charts |
| **Reports** | Branded PDF with charts, multi-sheet Excel workbook, UTF-8 CSV |
| **Documents** | Keyword search and overview for PDF / Word / TXT files |
| **Privacy** | All maths runs locally; files are never executed; no key = no external calls |
| **Large files** | Chunked CSV parsing, a row cap with an explicit "partial data" banner, and a RAM-aware guard that refuses uploads it cannot analyse correctly |
| **Access control** | Optional admin PIN gate (`DATAMIND_PIN`) with attempt lockout and a one-click session lock |

### Large files (MB / GB)

DataMind AI never invents numbers, so it also refuses work it cannot finish correctly:

* **Fits in memory** → every row is parsed and analysed (up to `MAX_ROWS`, default
  500,000). KPIs, insights and reports are exact for the loaded rows.
* **Too large for the host** → the upload is rejected *before* analysis with the file size,
  the estimated RAM requirement and the free RAM. Nothing half-parsed is ever shown.
* **Beyond `MAX_ROWS`** → the file loads with a **partial analysis** banner that states
  exactly how many rows were kept.
* **GB-sized files** need more RAM than a free cloud tier provides. Split the file, export a
  narrower extract (fewer columns/rows), or run the app locally / on a larger host.

CSV/TSV files are read in 100k-row chunks, so peak memory stays close to the kept rows
instead of duplicating the whole file. The Settings page shows the detected free RAM and
the largest CSV/Excel file that is safe on the current host.

### Admin PIN lock

Set `DATAMIND_PIN` (environment variable or `.env`) and the app opens behind an unlock
screen: only someone with the PIN can use it. Five wrong attempts trigger a 60-second
cooldown, and the sidebar has a **Lock app** button. When `DATAMIND_PIN` is empty the gate
is disabled (handy for local development). The PIN is never written to the repository —
set it on the host, e.g. in Render under *Environment*.

### The most important guarantee

> **The language model never produces a number.** It may choose *which* tool to call and
> explain the result, but every figure shown in the app comes from a pandas/DuckDB
> calculation executed locally. In local mode even the tool selection is deterministic.

---

## 🚀 Quick start

```bash
# 1. (recommended) create a virtual environment
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

# 2. install dependencies
pip install -r requirements.txt

# 3. run
streamlit run app.py
```

The app opens at <http://localhost:8501>.

### Windows without a virtual environment

```powershell
pip install -r requirements.txt
streamlit run app.py
```

---

## 🔑 Optional: connect an LLM

Copy `.env.example` to `.env`, add **one** key and restart the app.

```bash
GROQ_API_KEY=gsk_...
# or
OPENAI_API_KEY=sk-...
# or
GEMINI_API_KEY=...
```

| Provider | Free tier | Default model |
| --- | --- | --- |
| **Groq** (recommended) | ✅ generous free tier — <https://console.groq.com/keys> | `llama-3.3-70b-versatile` |
| OpenAI | Paid — <https://platform.openai.com/api-keys> | `gpt-4o-mini` |
| Gemini | ✅ free tier — <https://aistudio.google.com/apikey> | `gemini-2.0-flash` |

Provider selection order when `LLM_PROVIDER=auto`: **Groq → OpenAI → Gemini**.
Force one with `LLM_PROVIDER=groq|openai|gemini`, or force offline mode with
`LLM_PROVIDER=local`.

> Without a key, the app automatically uses the built-in planner. Every page and export
> still works; only the wording of chat answers is rule-based instead of generative.

### What changes with a key?

* Free-form questions that don't match the built-in intents ("why did the West region
  underperform in Q3?").
* Multi-step tool chains chosen by the model.
* Friendlier explanations and recommendations around the verified numbers.

---

## 🧭 Using the app

1. **Home** — load a sample dataset or upload your own file from the sidebar.
2. **Overview** — preview, column profiles, quality issues, statistics and parser warnings.
3. **Insights** — priority-ranked findings with fact, interpretation, recommendation and the
   calculation used.
4. **Ask AI** — chat with the data. Click a suggestion or type your own question.
5. **Dashboard** — auto-generated KPIs and charts plus a custom chart builder.
6. **Reports** — generate and download PDF / Excel / CSV.
7. **Settings** — provider status, limits, `.env` template and session management.

### Example questions

```
What is the total revenue?
Which city has the highest revenue?
Show top 10 products by profit
Monthly trend of sales
Compare North and South
Customers with spend above 50000
How many missing values are there?
Are there duplicates?
Is revenue correlated with profit?
Explain this dataset
sabse zyada revenue kis city ka hai?
kitne rows hain?
```

---

## 📁 Sample datasets

`scripts/make_samples.py` generates the files in `data/samples/`:

| File | Contents |
| --- | --- |
| `sales_data.xlsx` | 1,400+ sales rows across two sheets (`Sales`, `Targets`) with intentional duplicates/missing values |
| `hr_data.csv` | 320 employees with department, salary, performance and attrition |
| `customers.json` | 600 customers with spend, segment and churn flag |
| `quarterly_report.txt` | A short narrative report for the document pipeline |

Regenerate them any time:

```bash
python scripts/make_samples.py
```

The app can also load them directly from the **Home** page.

---

## 🧱 Architecture

```
app.py                     Streamlit entry point + routing
config.py                  Environment / settings resolution
core/
  file_handler.py          Validation + parsing (CSV, Excel, JSON, PDF, DOCX, TXT)
  data_processor.py        Dataset model, type inference, quality reports
  analysis_engine.py       Deterministic statistics (pandas)
  insight_engine.py        Rule-based insight generation
  registry.py              In-session dataset registry, joins, comparisons
  llm_provider.py          OpenAI-compatible client (Groq / OpenAI / Gemini) + local mode
  agent.py                 Tool-calling LLM loop + deterministic LocalPlanner
tools/
  dataset_tools.py         Structure, summaries, missing values, duplicates
  analysis_tools.py        Stats, grouping, filters, trends, correlations, outliers
  chart_tools.py           Chart generation + recommendations
  document_tools.py        Document search / overview
  report_tools.py          Report export
dashboard/
  chart_generator.py       Plotly builders + automatic chart recommendation
  dashboard_generator.py   KPIs + dashboard composition
reports/
  report_generator.py      PDF (ReportLab + matplotlib), Excel, CSV
components/                UI pages, sidebar, session state, design system
tests/                     pytest suite
data/samples/              Sample datasets
scripts/                   Sample generator + end-to-end smoke test
```

### Data flow

```
upload → file_handler → Dataset (typed) → registry
                               │
              ┌────────────────┼─────────────────┐
              ▼                ▼                 ▼
        insight_engine   dashboard/charts   agent tools
              │                │                 │
              └────────► UI pages ◄──── LLM (optional, plans only)
                               │
                        report_generator
```

### Type inference

Strings that are ≥95 % numeric become numeric, ≥95 % date-like become datetimes
(including day-first formats without ambiguous guessing), and true/false text becomes
boolean. Every conversion is recorded and shown in the UI and the report, so nothing is
changed silently.

---

## 🧪 Tests

```bash
python -m pytest tests -q
```

The suite covers:

* File validation and parsing (CSV, JSON, multi-sheet Excel, text, corrupt files)
* Statistics, grouping, filters, time series, correlations, crosstab and quality reports
* Insights, chart building, dashboard composition
* PDF / Excel / CSV report generation
* Local planner and agent behaviour, including Hinglish questions

A heavier end-to-end check (parses the sample files, runs the planner, builds every chart
and report) is available as:

```bash
python scripts/smoke_test.py
```

---

## ⚙️ Configuration reference

| Variable | Default | Purpose |
| --- | --- | --- |
| `LLM_PROVIDER` | `auto` | `auto`, `groq`, `openai`, `gemini` or `local` |
| `GROQ_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY` | — | Provider credentials |
| `GROQ_MODEL` / `OPENAI_MODEL` / `GEMINI_MODEL` | provider default | Override the model |
| `LLM_TEMPERATURE` | `0.2` | Sampling temperature |
| `LLM_MAX_TOKENS` | `1200` | Max answer length |
| `LLM_TIMEOUT_SECONDS` | `60` | HTTP timeout |
| `MAX_FILE_SIZE_MB` | `250` | Upload size limit |
| `PREVIEW_ROWS` | `100` | Rows shown in previews |
| `MAX_INSIGHTS` | `12` | Maximum insights generated |
| `MAX_CHART_CATEGORIES` | `15` | Categories per chart |
| `AGENT_MAX_ITERATIONS` | `6` | Max tool-calling steps |
| `AGENT_MAX_ROWS_RETURNED` | `50` | Rows returned by a tool |
| `OCR_ENABLED` | `false` | OCR for scanned PDFs (requires Tesseract) |

---

## 🔒 Privacy & security

* Uploaded files are processed **in memory**; nothing is written to disk by the app.
* All calculations run locally with pandas.
* Data is only sent to an LLM provider if you configure a key **and** ask a chat question.
  The prompt contains the column schema and small samples — never the full file.
* Document text is treated as untrusted data: prompt-injection text inside a PDF cannot
  change the agent's rules.
* No shell commands, dynamic imports or code execution are performed on uploaded content.

---

## 🩺 Troubleshooting

| Problem | Fix |
| --- | --- |
| `reportlab` install pulls an incompatible Pillow | `pip install "reportlab>=4.2,<5"` |
| `.xls` files fail | `pip install xlrd` |
| PDF text is empty (scanned document) | Enable OCR: install `pytesseract` + Tesseract, set `OCR_ENABLED=true` |
| `streamlit: command not found` | `python -m streamlit run app.py` |
| LLM answers not appearing | Check **Settings → Providers**; ensure `.env` is in the project root and restart |
| Very large files are slow | Increase memory or split the file; the app caps previews and tool output automatically |
| Charts show "column not found" | The active dataset changed — switch datasets in the sidebar |

---

## 🛠️ Tech stack

* **Streamlit** — UI
* **pandas / NumPy** — data processing and all maths
* **Plotly** — interactive charts
* **ReportLab + matplotlib** — PDF reports
* **openpyxl / xlrd** — Excel
* **pypdf / python-docx** — documents
* **requests** — OpenAI-compatible provider calls
* **DuckDB** — available for heavier analysis
* **pytest** — tests

---

## 📌 Limitations

* Automatic type inference can misclassify genuinely mixed columns; the UI shows what was
  converted so you can verify it.
* Correlations are descriptive, not causal.
* Outliers are flagged with the IQR method and never removed automatically.
* The local planner understands a broad but finite set of question patterns; add an LLM key
  for truly open-ended questions.
* OCR is optional and disabled by default.

---

Built as a complete, runnable project — no placeholder buttons, no hardcoded answers.
Every number is traceable to the calculation shown next to it.
