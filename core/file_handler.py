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
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from config import SETTINGS

MAX_ROWS = 500_000
MAX_TEXT_CHARS = 400_000
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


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


def _clean_frame(df: pd.DataFrame, max_rows: int = MAX_ROWS) -> tuple[pd.DataFrame, list[str]]:
    warnings: list[str] = []
    if df is None or df.empty:
        return pd.DataFrame(), warnings

    df = df.copy()
    df.columns = sanitize_columns(df.columns)

    if len(df) > max_rows:
        warnings.append(
            f"Dataset had {len(df):,} rows; only the first {max_rows:,} were loaded."
        )
        df = df.head(max_rows)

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
    return df, warnings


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


def _sniff_delimiter(sample: str) -> str | None:
    try:
        dialect = csv.Sniffer().sniff(sample[:8192], delimiters=",;\t|")
        return dialect.delimiter
    except Exception:
        counts = {d: sample.count(d) for d in [",", ";", "\t", "|"]}
        best = max(counts, key=counts.get)
        return best if counts[best] > 0 else None


def _read_delimited(data: bytes, filename: str) -> TableSource:
    text, encoding = _decode_bytes(data)
    if not text.strip():
        raise FileParseError("The file contains no readable text.")

    sample = text[:8192]
    delimiter = _sniff_delimiter(sample)
    if delimiter is None:
        # Single column file - keep it as a one column table.
        lines = [ln for ln in text.splitlines() if ln.strip()]
        df = pd.DataFrame({"value": lines[:MAX_ROWS]})
        return TableSource(
            name=Path(filename).stem,
            filename=filename,
            df=df,
            warnings=[f"No delimiter detected; imported as a single text column (encoding: {encoding})."],
        )

    try:
        df = pd.read_csv(
            io.StringIO(text),
            sep=delimiter,
            engine="python",
            on_bad_lines="skip",
        )
    except Exception as exc:  # noqa: BLE001
        raise FileParseError(f"Could not parse the delimited file: {exc}") from exc

    df, warnings = _clean_frame(df)
    warnings.append(f"Detected delimiter '{delimiter}' and encoding '{encoding}'.")
    return TableSource(name=Path(filename).stem, filename=filename, df=df, warnings=warnings)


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
        df, warnings = _clean_frame(df)
        if df.empty or df.shape[1] == 0:
            continue
        sources.append(
            TableSource(
                name=f"{Path(filename).stem} · {sheet}",
                filename=filename,
                df=df,
                sheet=sheet,
                warnings=warnings,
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

    df, warnings = _clean_frame(df)
    if df.empty:
        raise FileParseError("The JSON file did not contain any tabular records.")
    return TableSource(name=Path(filename).stem, filename=filename, df=df, warnings=warnings)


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
    text, encoding = _decode_bytes(data)
    text = sanitize_text(text)
    if not text:
        raise FileParseError("The text file is empty.")

    delimiter = _sniff_delimiter(text[:8192])
    first_lines = [ln for ln in text.splitlines()[:50] if ln.strip()]
    if delimiter and len(first_lines) >= 2:
        counts = [len(ln.split(delimiter)) for ln in first_lines]
        if min(counts) >= 2 and max(counts) == min(counts):
            return [_read_delimited(data, filename)]

    return [
        DocumentSource(
            name=Path(filename).stem,
            filename=filename,
            text=text,
            pages=1,
            warnings=[f"Imported as plain text (encoding: {encoding})."],
        )
    ]


# --------------------------------------------------------------------------- #
# public API
# --------------------------------------------------------------------------- #
def load_upload(data: bytes, filename: str) -> LoadedFile:
    """Parse an uploaded file into one or more table/document sources."""
    validate_upload(filename, len(data))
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
            clean, warns = _clean_frame(frame)
            if not clean.empty:
                loaded.sources.append(
                    TableSource(
                        name=f"{doc.name} · table {idx + 1}",
                        filename=filename,
                        df=clean,
                        sheet=f"table_{idx + 1}",
                        warnings=warns,
                    )
                )
    elif ext == ".docx":
        doc = _read_docx(data, filename)
        loaded.sources = [doc]
        for idx, frame in enumerate(doc.tables):
            clean, warns = _clean_frame(frame)
            if not clean.empty:
                loaded.sources.append(
                    TableSource(
                        name=f"{doc.name} · table {idx + 1}",
                        filename=filename,
                        df=clean,
                        sheet=f"table_{idx + 1}",
                        warnings=warns,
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
