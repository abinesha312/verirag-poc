from __future__ import annotations

import io
import re
from pathlib import Path

_NUM_RE = re.compile(
    r"(?P<num>\d+(?:\.\d+)?)\s*(?P<unit>%|percent|p\s*[<=]\s*|n\s*=\s*)?",
    re.IGNORECASE,
)
_P_RE = re.compile(r"p\s*([<>=])\s*(0?\.\d+)", re.IGNORECASE)
_N_RE = re.compile(r"\bn\s*=\s*(\d+)", re.IGNORECASE)
_PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")


def extract_pdf_bytes(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    pages = []
    for page in reader.pages:
        text = page.extract_text() or ""
        pages.append(text)
    return "\n".join(pages)


def extract_pdf_path(path: str | Path) -> str:
    return extract_pdf_bytes(Path(path).read_bytes())


def percentages(text: str) -> list[float]:
    return [float(m.group(1)) for m in _PCT_RE.finditer(text)]


def p_values(text: str) -> list[tuple[str, float]]:
    out: list[tuple[str, float]] = []
    for m in _P_RE.finditer(text):
        out.append((m.group(1), float(m.group(2))))
    return out


def sample_sizes(text: str) -> list[int]:
    return [int(m.group(1)) for m in _N_RE.finditer(text)]


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]
