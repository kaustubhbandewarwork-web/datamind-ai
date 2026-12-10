"""
Safe file ingestion for DataMind AI.

Everything that arrives from a user is treated as untrusted data:

* the extension and the size are validated before any parser touches it,
* parsers are limited to *reading* content - no macros, no formulas are
  evaluated, no embedded code is executed,
* text extracted from PDF/Word/TXT is sanitised and later wrapped in explicit
  "untrusted data" delimiters before it can reach an LLM,
* every failure produces a clear, user facing message instead of a traceback.
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from config import SETTINGS

MAX_ROWS = SETTINGS.max_rows
MAX_TEXT_CHARS = 400_000
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# --- memory planning ------------------------------------------------------- #
# Parsing is done in memory, so a file that is much larger than the free RAM of
# the host would either crash the worker or silently produce nonsense.  We
# estimate the peak requirement from the file size and refuse an upload that
# cannot be analysed safely instead of returning a half-finished answer.
MEMORY_BASE_MB = 20.0        # extra working copy on top of the parsed frame
MEMORY_HEADROOM_MB = 50.0    # keep the process responsive while it works
MEMORY_FACTORS = {
    ".csv": 6.0,
    ".tsv": 6.0,
    ".json": 9.0,
    ".xlsx": 16.0,
    ".xlsm": 16.0,
    ".xls": 16.0,
    ".pdf": 8.0,
    ".docx": 8.0,
    ".txt": 5.0,
}


class FileValidationError(ValueError):
    """Raised when an upload is rejected before parsing."""


class FileParseError(RuntimeError):
    """Raised when a supported file could not be parsed."""


@dataclass
class TableSource:
    """A tabular dataset extracted from an upload."""

    name: str
    filename: str
    df: pd.DataFrame
    sheet: str | None = None
    warnings: list[str] = field(default_factory=list)
    truncated: bool = False

    @property
    def kind(self) -> str:
        return "table"

    @property
    def rows(self) -> int:
        return int(self.df.shape[0])

    @property
    def columns(self) -> int:
        return int(self.df.shape[1])


@dataclass
class DocumentSource:
    """A text-only dataset extracted from a PDF / Word / TXT file."""

    name: str
    filename: str
    text: str
    pages: int = 1
    warnings: list[str] = field(default_factory=list)
    tables: list[pd.DataFrame] = field(default_factory=list)

    @property
    def kind(self) -> str:
        return "document"

    @property
    def rows(self) -> int:
        return len([ln for ln in self.text.splitlines() if ln.strip()])

    @property
    def columns(self) -> int:
        return 1


@dataclass
class LoadedFile:
    """Everything extracted from a single upload."""

    filename: str
    sources: list[TableSource | DocumentSource] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def tables(self) -> list[TableSource]:
        return [s for s in self.sources if isinstance(s, TableSource)]

    @property
    def documents(self) -> list[DocumentSource]:
        return [s for s in self.sources if isinstance(s, DocumentSource)]


# --------------------------------------------------------------------------- #
# validation helpers
# --------------------------------------------------------------------------- #
def _read_int_file(path: str) -> int | None:
    try:
        with open(path, encoding="utf-8") as handle:
            return int(handle.read().strip())
    except Exception:  # noqa: BLE001 - missing file / bad value
        return None


def _cgroup_memory_mb() -> float | None:
    """Free memory inside a container cgroup (Docker / Render / Kubernetes)."""
    limit = _read_int_file("/sys/fs/cgroup/memory.max")
    usage = _read_int_file("/sys/fs/cgroup/memory.current")
    if limit is None:
        limit = _read_int_file("/sys/fs/cgroup/memory/memory.limit_in_bytes")
        usage = _read_int_file("/sys/fs/cgroup/memory/memory.usage_in_bytes")
    # "max" (v2) or the huge v1 sentinel both mean "unlimited".
    if limit is None or limit <= 0 or limit >= (1 << 60):
        return None
    return max(0.0, (limit - (usage or 0)) / (1024 * 1024))


def available_memory_mb() -> float | None:
    """Best-effort free RAM of the current host, in MB (None = unknown)."""
    cgroup = _cgroup_memory_mb()
    if cgroup is not None:
        return cgroup

    try:  # preferred: real available memory, not total
        import psutil  # type: ignore

        return float(psutil.virtual_memory().available) / (1024 * 1024)
    except Exception:  # noqa: BLE001 - psutil is optional
        pass

    try:  # Linux hosts always expose this
        with open("/proc/meminfo", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("MemAvailable:"):
                    return float(line.split()[1]) / 1024
    except Exception:  # noqa: BLE001 - not Linux
        pass

    raw = os.getenv("DATAMIND_RAM_MB")
    try:
        return float(raw) if raw else None
    except (TypeError, ValueError):
        return None


def estimate_peak_memory_mb(size_bytes: int, ext: str) -> float:
    """Estimated *extra* RAM needed to parse a file of ``size_bytes``."""
    size_mb = max(0.0, size_bytes) / (1024 * 1024)
    factor = MEMORY_FACTORS.get(ext.lower(), 8.0)
    return MEMORY_BASE_MB + size_mb * factor


def capacity_summary() -> dict:
    """Upload limits, plus the largest file each type can safely handle here.

    Values are computed from the *available* RAM so the UI can tell the truth
    instead of advertising a 250 MB limit on a 512 MB host.
    """
    limit = SETTINGS.max_file_size_mb
    free = available_memory_mb()
    safe: dict[str, float] = {}
    for ext, factor in MEMORY_FACTORS.items():
        if free is None:
            safe[ext] = float(limit)
            continue
        budget = max(0.0, free - MEMORY_HEADROOM_MB - MEMORY_BASE_MB)
        safe[ext] = round(min(float(limit), budget / factor), 1)
    return {
        "ram_mb": round(free) if free is not None else None,
        "file_limit_mb": limit,
        "safe_mb": safe,
        "max_rows": MAX_ROWS,
    }


def check_memory_budget(filename: str, size_bytes: int) -> None:
    """Reject uploads that cannot be analysed without exhausting host memory."""
    free = available_memory_mb()
    if free is None:
        return
    ext = file_extension(filename)
    peak = estimate_peak_memory_mb(size_bytes, ext)
    if peak <= max(0.0, free - MEMORY_HEADROOM_MB):
        return
    size_mb = size_bytes / (1024 * 1024)
    raise FileValidationError(
        f"{filename} is {size_mb:.1f} MB. Analysing it needs roughly {peak:.0f} MB of RAM, "
        f"but this server has about {free:.0f} MB free. The upload was stopped so the result "
        "would not be incomplete or misleading. Split the file into smaller parts, export a "
        "narrower extract (fewer columns / rows), or run DataMind AI on a machine with more "
        "memory."
    )


def file_extension(filename: str) -> str:
    return Path(filename or "").suffix.lower()


def validate_upload(filename: str, size_bytes: int) -> None:
    ext = file_extension(filename)
    if not filename:
        raise FileValidationError("No file name was provided.")
    if ext not in SETTINGS.allowed_extensions:
        allowed = ", ".join(sorted(SETTINGS.allowed_extensions))
        raise FileValidationError(
            f"'{ext or 'unknown'}' files are not supported. Allowed types: {allowed}."
        )
    if size_bytes <= 0:
        raise FileValidationError("The file is empty (0 bytes).")
    limit = SETTINGS.max_file_size_mb * 1024 * 1024
    if size_bytes > limit:
        raise FileValidationError(
            f"File is {size_bytes / 1024 / 1024:.1f} MB which exceeds the "
            f"{SETTINGS.max_file_size_mb} MB limit."
        )


def sanitize_text(raw: str, limit: int = MAX_TEXT_CHARS) -> str:
    """Normalise and bound untrusted text before it enters the app."""
    if not raw:
        return ""
    text = CONTROL_CHARS_RE.sub(" ", raw)
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    return text.strip()[:limit]


def sanitize_columns(columns: Iterable) -> list[str]:
    seen: dict[str, int] = {}
    out: list[str] = []
    for idx, col in enumerate(columns):
        name = str(col).strip() if col is not None else ""
        name = re.sub(r"\s+", " ", name)
        if not name or name.lower().startswith("unnamed"):
            name = f"column_{idx + 1}"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 1
        out.append(name)
    return out


def _clean_frame(
    df: pd.DataFrame,
    max_rows: int | None = None,
    truncated_input: bool = False,
) -> tuple[pd.DataFrame, list[str], bool]:
    """Clean a parsed frame and report whether only part of the file was kept."""
    max_rows = MAX_ROWS if max_rows is None else max_rows
    warnings: list[str] = []
    if df is None or df.empty:
        return pd.DataFrame(), warnings, False

    source_rows = len(df)
    df = df.copy()
    df.columns = sanitize_columns(df.columns)

    truncated = bool(truncated_input)
    if len(df) > max_rows:
        truncated = True
        df = df.head(max_rows)

    if truncated:
        if truncated_input:
            detail = (
                f"the file is larger than the {max_rows:,}-row limit, so only the first "
                f"{max_rows:,} rows were loaded"
            )
        else:
            detail = (
                f"the file had {source_rows:,} rows, so only the first {max_rows:,} were loaded"
            )
        warnings.append(
            f"Partial analysis: {detail}. Every number on the dashboard, insights and reports "
            "describes these loaded rows only."
        )

    # Drop fully empty rows / columns which Excel files often carry over.
    empty_cols = [c for c in df.columns if df[c].isna().all()]
    if empty_cols:
        df = df.drop(columns=empty_cols)
        warnings.append(f"Dropped {len(empty_cols)} completely empty column(s).")

    df = df.dropna(how="all")

    for col in df.columns:
        if pd.api.types.is_object_dtype(df[col]) or str(df[col].dtype) == "str":
            df[col] = (
                df[col]
                .astype("string")
                .str.replace(r"\s+", " ", regex=True)
                .str.strip()
            )
            df[col] = df[col].replace({"": pd.NA})
    return df, warnings, truncated


# --------------------------------------------------------------------------- #
# CSV / delimited text
# --------------------------------------------------------------------------- #
def _decode_bytes(data: bytes) -> tuple[str, str]:
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace"), "utf-8 (with replacement)"


def _detect_encoding(data: bytes) -> tuple[str, str]:
    """Guess the text encoding from a small prefix instead of decoding the file."""
    if data.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig", "utf-8-sig"
    probe = data[:65536]
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            probe.decode(enc)
            return enc, enc
        except UnicodeDecodeError:
            continue
    return "utf-8", "utf-8 (with replacement)"


def _sniff_delimiter(sample: str) -> str | None:
    try:
        dialect = csv.Sniffer().sniff(sample[:8192], delimiters=",;\t|")
        return dialect.delimiter
    except Exception:
        counts = {d: sample.count(d) for d in [",", ";", "\t", "|"]}
        best = max(counts, key=counts.get)
        return best if counts[best] > 0 else None


def _parse_delimited(data: bytes, delimiter: str, encoding: str) -> tuple[pd.DataFrame, bool]:
    """Read a delimited file in chunks, stopping once the row limit is reached.

    Chunking keeps peak memory close to the size of the kept rows instead of
    materialising the whole file twice (bytes + decoded text + frame).
    Returns ``(frame, hit_row_limit)``.
    """
    chunks: list[pd.DataFrame] = []
    rows = 0
    hit_cap = False

    try:
        reader = pd.read_csv(
            io.BytesIO(data),
            sep=delimiter,
            encoding=encoding,
            engine="c",
            on_bad_lines="skip",
            chunksize=100_000,
        )
    except Exception:  # noqa: BLE001 - fall back to the tolerant engine below
        reader = None

    if reader is not None:
        try:
            for chunk in reader:
                if rows >= MAX_ROWS:
                    hit_cap = len(chunk) > 0
                    break
                chunks.append(chunk)
                rows += len(chunk)
        except Exception:  # noqa: BLE001 - malformed quoting etc.
            chunks.clear()
            reader = None
        else:
            if chunks:
                frame = pd.concat(chunks, ignore_index=True)
                return frame, hit_cap
            return pd.DataFrame(), False

    try:  # python engine is slower but tolerates irregular quoting
        frame = pd.read_csv(
            io.BytesIO(data),
            sep=delimiter,
            encoding=encoding,
            engine="python",
            on_bad_lines="skip",
            nrows=MAX_ROWS,
        )
    except Exception as exc:  # noqa: BLE001
        raise FileParseError(f"Could not parse the delimited file: {exc}") from exc
    return frame, len(frame) >= MAX_ROWS


def _read_delimited(data: bytes, filename: str) -> TableSource:
    encoding, encoding_label = _detect_encoding(data)
    sample = data[:65536].decode(encoding, errors="replace")
    if not sample.strip():
        raise FileParseError("The file contains no readable text.")

    delimiter = _sniff_delimiter(sample)
    if delimiter is None:
        # Single column file - read line by line so a huge text file never has
        # to be copied into one giant Python string.
        lines: list[str] = []
        for raw in io.BytesIO(data):
            line = raw.decode(encoding, errors="replace").strip()
            if line:
                lines.append(line)
            if len(lines) >= MAX_ROWS:
                break
        truncated = len(lines) >= MAX_ROWS
        warnings = [
            f"No delimiter detected; imported as a single text column (encoding: {encoding_label})."
        ]
        if truncated:
            warnings.append(
                f"Partial analysis: only the first {MAX_ROWS:,} lines were loaded."
            )
        return TableSource(
            name=Path(filename).stem,
            filename=filename,
            df=pd.DataFrame({"value": lines}),
            warnings=warnings,
            truncated=truncated,
        )

    frame, hit_cap = _parse_delimited(data, delimiter, encoding)
    df, warnings, truncated = _clean_frame(frame, truncated_input=hit_cap)
    warnings.append(f"Detected delimiter '{delimiter}' and encoding '{encoding_label}'.")
    return TableSource(
        name=Path(filename).stem,
        filename=filename,
        df=df,
        warnings=warnings,
        truncated=truncated,
    )


# --------------------------------------------------------------------------- #
# Excel
# --------------------------------------------------------------------------- #
def _read_excel(data: bytes, filename: str) -> list[TableSource]:
    ext = file_extension(filename)
    engine = "openpyxl"
    if ext == ".xls":
        try:
            import xlrd  # noqa: F401
        except ImportError as exc:
            raise FileParseError(
                "Legacy .xls files need the optional 'xlrd' package. "
                "Install it with: pip install xlrd==2.0.1 "
                "or re-save the file as .xlsx in Excel."
            ) from exc
        engine = "xlrd"

    try:
        excel = pd.ExcelFile(io.BytesIO(data), engine=engine)
    except Exception as exc:  # noqa: BLE001
        raise FileParseError(
            f"Could not open the Excel workbook. It may be corrupt or password protected. ({exc})"
        ) from exc

    sources: list[TableSource] = []
    for idx, sheet in enumerate(excel.sheet_names[: SETTINGS.max_sheets]):
        try:
            df = excel.parse(sheet_name=sheet, header=0)
        except Exception as exc:  # noqa: BLE001
            sources.append(
                TableSource(
                    name=f"{Path(filename).stem} · {sheet}",
                    filename=filename,
                    df=pd.DataFrame(),
                    sheet=sheet,
                    warnings=[f"Sheet '{sheet}' could not be read: {exc}"],
                )
            )
            continue
        if df is None or df.empty:
            continue
        df, warnings, truncated = _clean_frame(df)
        if df.empty or df.shape[1] == 0:
            continue
        sources.append(
            TableSource(
                name=f"{Path(filename).stem} · {sheet}",
                filename=filename,
                df=df,
                sheet=sheet,
                warnings=warnings,
                truncated=truncated,
            )
        )

    if not sources:
        raise FileParseError(
            "No readable, non-empty sheet was found in this workbook."
        )
    return sources


# --------------------------------------------------------------------------- #
# JSON
# --------------------------------------------------------------------------- #
def _read_json(data: bytes, filename: str) -> TableSource:
    text, _ = _decode_bytes(data)
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise FileParseError(f"Invalid JSON: {exc.msg} at line {exc.lineno}.") from exc

    df: pd.DataFrame
    if isinstance(payload, list):
        df = pd.json_normalize(payload)
    elif isinstance(payload, dict):
        list_keys = [k for k, v in payload.items() if isinstance(v, list) and v]
        if len(list_keys) == 1:
            df = pd.json_normalize(payload[list_keys[0]])
        elif list_keys:
            key = max(list_keys, key=lambda k: len(payload[k]))
            df = pd.json_normalize(payload[key])
        else:
            df = pd.json_normalize([payload])
    else:
        df = pd.DataFrame({"value": [payload]})

    df, warnings, truncated = _clean_frame(df)
    if df.empty:
        raise FileParseError("The JSON file did not contain any tabular records.")
    return TableSource(
        name=Path(filename).stem,
        filename=filename,
        df=df,
        warnings=warnings,
        truncated=truncated,
    )


# --------------------------------------------------------------------------- #
# PDF
# --------------------------------------------------------------------------- #
def _looks_tabular(lines: list[str]) -> bool:
    """Heuristic: a block of lines with a consistent number of columns."""
    if len(lines) < 3:
        return False
    widths = [len([c for c in re.split(r"\s{2,}|\t|\|", ln.strip()) if c]) for ln in lines]
    common = max(set(widths), key=widths.count)
    return common >= 3 and widths.count(common) >= max(3, int(len(lines) * 0.6))


def _text_blocks_to_frames(text: str) -> list[pd.DataFrame]:
    """Recover simple tables from extracted PDF text (best effort)."""
    frames: list[pd.DataFrame] = []
    blocks = [b for b in re.split(r"\n\s*\n", text) if b.strip()]
    for block in blocks:
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if not _looks_tabular(lines):
            continue
        rows = [[c.strip() for c in re.split(r"\s{2,}|\t|\|", ln.strip()) if c.strip()] for ln in lines]
        width = max(len(r) for r in rows)
        rows = [r + [""] * (width - len(r)) for r in rows]
        header = rows[0]
        frames.append(pd.DataFrame(rows[1:], columns=header))
    return frames


def _ocr_pdf(data: bytes) -> tuple[str, list[str]]:
    """Best-effort OCR for scanned PDFs. Only called when OCR_ENABLED=true."""
    try:
        import pytesseract
        from PIL import Image
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise FileParseError(
            "OCR is enabled but 'pytesseract' and 'Pillow' are not installed. "
            "Run: pip install pytesseract pillow"
        ) from exc

    warnings: list[str] = []
    images: list[Any] = []
    try:  # PyMuPDF is the fastest renderer when available
        import fitz  # type: ignore

        document = fitz.open(stream=data, filetype="pdf")
        for page in document[:400]:
            pixmap = page.get_pixmap(dpi=200)
            images.append(Image.open(io.BytesIO(pixmap.tobytes("png"))))
        document.close()
    except ImportError:
        try:
            from pdf2image import convert_from_bytes  # type: ignore

            images = convert_from_bytes(data, dpi=200, first_page=1, last_page=400)
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise FileParseError(
                "OCR needs a PDF renderer. Install PyMuPDF (`pip install pymupdf`) "
                "or pdf2image plus the Poppler binaries."
            ) from exc

    chunks: list[str] = []
    for index, image in enumerate(images, start=1):
        try:
            chunks.append(pytesseract.image_to_string(image) or "")
        except Exception as exc:  # noqa: BLE001 - Tesseract missing/broken
            raise FileParseError(
                "OCR failed. Make sure the Tesseract executable is installed and on PATH "
                f"(error: {exc})."
            ) from exc

    if images:
        warnings.append(f"OCR was used to read {len(images)} scanned page(s).")
    return sanitize_text("\n\n".join(chunk for chunk in chunks if chunk.strip())), warnings


def _read_pdf(data: bytes, filename: str) -> DocumentSource:
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover
        raise FileParseError("PDF support requires 'pypdf'. Install: pip install pypdf") from exc

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:  # noqa: BLE001
                raise FileParseError("This PDF is password protected and cannot be read.")
    except FileParseError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise FileParseError(f"Could not open the PDF: {exc}") from exc

    pages_text: list[str] = []
    empty_pages = 0
    for page in reader.pages[:400]:
        try:
            chunk = page.extract_text() or ""
        except Exception:  # noqa: BLE001
            chunk = ""
        if chunk.strip():
            pages_text.append(chunk)
        else:
            empty_pages += 1

    warnings: list[str] = []
    text = sanitize_text("\n\n".join(pages_text))

    if not text and SETTINGS.ocr_enabled:
        text, ocr_warnings = _ocr_pdf(data)
        warnings.extend(ocr_warnings)

    if not text:
        hint = ""
        if empty_pages:
            hint = (
                " This looks like a scanned PDF (image only). Enable OCR "
                "(OCR_ENABLED=true with pytesseract + Tesseract installed) to read it."
            )
        raise FileParseError("No selectable text could be extracted from this PDF." + hint)

    if empty_pages:
        warnings.append(f"{empty_pages} page(s) contained no selectable text (scanned images?).")

    tables = _text_blocks_to_frames(text)
    if tables:
        warnings.append(f"Recovered {len(tables)} table-like block(s) from the PDF text.")

    return DocumentSource(
        name=Path(filename).stem,
        filename=filename,
        text=text,
        pages=len(reader.pages),
        warnings=warnings,
        tables=tables,
    )


# --------------------------------------------------------------------------- #
# Word
# --------------------------------------------------------------------------- #
def _read_docx(data: bytes, filename: str) -> DocumentSource:
    try:
        import docx
    except ImportError as exc:  # pragma: no cover
        raise FileParseError("Word support requires 'python-docx'. Install: pip install python-docx") from exc

    try:
        document = docx.Document(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise FileParseError(
            f"Could not open the Word document. Older .doc files must be re-saved as .docx. ({exc})"
        ) from exc

    parts: list[str] = []
    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            parts.append(paragraph.text)

    tables: list[pd.DataFrame] = []
    for table in document.tables:
        rows = []
        for row in table.rows:
            rows.append([cell.text.strip() for cell in row.cells])
        if len(rows) >= 2 and rows[0]:
            width = max(len(r) for r in rows)
            rows = [r + [""] * (width - len(r)) for r in rows]
            header = [h or f"column_{i + 1}" for i, h in enumerate(rows[0])]
            tables.append(pd.DataFrame(rows[1:], columns=header))

    text = sanitize_text("\n".join(parts))
    warnings: list[str] = []
    if tables:
        warnings.append(f"Found {len(tables)} table(s) inside the document.")
    if not text and not tables:
        raise FileParseError("This Word document contains no readable text or tables.")

    return DocumentSource(
        name=Path(filename).stem,
        filename=filename,
        text=text,
        pages=max(1, len(document.sections)),
        warnings=warnings,
        tables=tables,
    )


# --------------------------------------------------------------------------- #
# plain text
# --------------------------------------------------------------------------- #
def _read_plain_text(data: bytes, filename: str) -> list[TableSource | DocumentSource]:
    # Only the first ~400k characters of a text document are analysable, so
    # avoid decoding more than that on very large files.
    limit_bytes = MAX_TEXT_CHARS * 4
    oversized = len(data) > limit_bytes
    text, encoding = _decode_bytes(data[:limit_bytes])
    text = sanitize_text(text)
    if not text:
        raise FileParseError("The text file is empty.")

    delimiter = _sniff_delimiter(text[:8192])
    first_lines = [ln for ln in text.splitlines()[:50] if ln.strip()]
    if delimiter and len(first_lines) >= 2:
        counts = [len(ln.split(delimiter)) for ln in first_lines]
        if min(counts) >= 2 and max(counts) == min(counts):
            return [_read_delimited(data, filename)]

    warnings = [f"Imported as plain text (encoding: {encoding})."]
    if oversized:
        warnings.append(
            f"Only the first {MAX_TEXT_CHARS:,} characters were read from this large text file."
        )
    return [
        DocumentSource(
            name=Path(filename).stem,
            filename=filename,
            text=text,
            pages=1,
            warnings=warnings,
        )
    ]


# --------------------------------------------------------------------------- #
# public API
# --------------------------------------------------------------------------- #
def load_upload(data: bytes, filename: str) -> LoadedFile:
    """Parse an uploaded file into one or more table/document sources."""
    validate_upload(filename, len(data))
    check_memory_budget(filename, len(data))
    ext = file_extension(filename)
    loaded = LoadedFile(filename=filename)

    if ext in {".csv", ".tsv"}:
        loaded.sources = [_read_delimited(data, filename)]
    elif ext in {".xlsx", ".xlsm", ".xls"}:
        loaded.sources = list(_read_excel(data, filename))
    elif ext == ".json":
        loaded.sources = [_read_json(data, filename)]
    elif ext == ".pdf":
        doc = _read_pdf(data, filename)
        loaded.sources = [doc]
        for idx, frame in enumerate(doc.tables):
            clean, warns, truncated = _clean_frame(frame)
            if not clean.empty:
                loaded.sources.append(
                    TableSource(
                        name=f"{doc.name} · table {idx + 1}",
                        filename=filename,
                        df=clean,
                        sheet=f"table_{idx + 1}",
                        warnings=warns,
                        truncated=truncated,
                    )
                )
    elif ext == ".docx":
        doc = _read_docx(data, filename)
        loaded.sources = [doc]
        for idx, frame in enumerate(doc.tables):
            clean, warns, truncated = _clean_frame(frame)
            if not clean.empty:
                loaded.sources.append(
                    TableSource(
                        name=f"{doc.name} · table {idx + 1}",
                        filename=filename,
                        df=clean,
                        sheet=f"table_{idx + 1}",
                        warnings=warns,
                        truncated=truncated,
                    )
                )
    elif ext in {".txt"}:
        loaded.sources = list(_read_plain_text(data, filename))
    else:  # pragma: no cover - guarded by validate_upload
        raise FileValidationError(f"Unsupported file type: {ext}")

    for source in loaded.sources:
        loaded.warnings.extend(source.warnings)

    if not loaded.sources:
        raise FileParseError("No data could be extracted from this file.")

    return loaded
