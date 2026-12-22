import asyncio
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from io import BytesIO

import pdfplumber

from src.idp_parser_edge.modules.sgs.domain.report import GRID_VALUE_FIELDS, SgsHeader, SgsMeasurement, SgsReport

_LABELS = {
    "methane": "methane",
    "ethane": "ethane",
    "propane": "propane",
    "iso butane": "iso_butane",
    "n-butane": "n_butane",
    "iso pentane": "iso_pentane",
    "n-pentane": "n_pentane",
    "n-hexane": "n_hexane",
    "nitrogen": "nitrogen",
    "oxygen": "oxygen",
    "carbon dioxide": "carbon_dioxide",
    "total": "total",
    "ghv volume": "ghv_volume",
    "wobbe index": "wobbe_index",
    "ghv mass": "ghv_mass",
    "lng density": "lng_density",
}
_TITLE = re.compile(r"\bTank\s+(\d+)\b", re.IGNORECASE)
_DATE = re.compile(r"^\d{2}/\d{2}/\d{4}$")
_NUMBER = re.compile(r"^-?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?$")
_TEMPERATURE = re.compile(r"@\s*(-?\d+(?:[.,]\d+)?)\s*°\s*C", re.IGNORECASE)
_HEADER = {
    "cliente": re.compile(r"^\s*CLIENTE\s*:\s*(.+?)\s*$", re.MULTILINE),
    "terminal": re.compile(r"^\s*TERMINAL\s*:\s*(.+?)\s*$", re.MULTILINE),
    "local": re.compile(r"^\s*LOCAL\s*:\s*(.+?)\s*$", re.MULTILINE),
}
_LINE_TOLERANCE = 3.0


class SgsParseError(Exception):
    pass


def parse_ptbr_number(text: str) -> Decimal:
    return Decimal(text.replace(".", "").replace(",", "."))


@dataclass
class _Table:
    titulo: str
    tank: int
    columns: list[tuple[str, float]] = field(default_factory=list)
    rows: dict[str, list[Decimal | None]] = field(default_factory=dict)
    temperature: Decimal | None = None


def _center(word: dict) -> float:
    return (word["x0"] + word["x1"]) / 2


def _lines(words: list[dict]) -> list[list[dict]]:
    lines: list[list[dict]] = []
    for word in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        if lines and abs(word["top"] - lines[-1][0]["top"]) <= _LINE_TOLERANCE:
            lines[-1].append(word)
        else:
            lines.append([word])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def _read_row(table: _Table, line: list[dict]) -> None:
    centers = [x for _, x in table.columns]
    spacing = min((b - a for a, b in zip(centers, centers[1:])), default=40.0)
    label_limit = centers[0] - spacing / 2

    label = " ".join(w["text"] for w in line if w["x1"] <= label_limit).strip().lower()
    key = _LABELS.get(label)
    if key is None:
        return

    values: list[Decimal | None] = [None] * len(centers)
    for word in line:
        if word["x1"] <= label_limit or not _NUMBER.match(word["text"]):
            continue
        distances = [abs(_center(word) - c) for c in centers]
        index = distances.index(min(distances))
        if distances[index] <= spacing / 2 and values[index] is None:
            try:
                values[index] = parse_ptbr_number(word["text"])
            except InvalidOperation:
                pass
    table.rows[key] = values

    if key == "lng_density":
        match = _TEMPERATURE.search(" ".join(w["text"] for w in line))
        if match:
            table.temperature = Decimal(match[1].replace(",", "."))


def _page_tables(page) -> list[_Table]:
    tables: list[_Table] = []
    current: _Table | None = None
    for line in _lines(page.extract_words()):
        text = " ".join(w["text"] for w in line)
        title = _TITLE.search(text)
        if title and not any(_DATE.match(w["text"]) for w in line):
            current = _Table(titulo=text.strip(), tank=int(title[1]))
            tables.append(current)
            continue
        if current is None:
            continue
        if not current.columns:
            current.columns = [(w["text"], _center(w)) for w in line if _DATE.match(w["text"])]
            continue
        _read_row(current, line)
    return [t for t in tables if t.columns and t.rows]


def _to_measurements(table: _Table) -> list[SgsMeasurement]:
    has_quality = "ghv_mass" in table.rows or "lng_density" in table.rows
    return [
        SgsMeasurement(
            titulo=table.titulo,
            tank=table.tank,
            data_referencia=date,
            values={key: table.rows[key][index] if key in table.rows else None for key in GRID_VALUE_FIELDS},
            lng_density_temperature=table.temperature,
            has_quality_metrics=has_quality,
        )
        for index, (date, _) in enumerate(table.columns)
    ]


def parse_sgs_pdf(content: bytes) -> SgsReport:
    try:
        pdf = pdfplumber.open(BytesIO(content))
    except Exception as error:
        raise SgsParseError("Não foi possível abrir o PDF do SGS (inválido ou corrompido)") from error

    with pdf:
        first_text = (pdf.pages[0].extract_text() or "") if pdf.pages else ""
        header = SgsHeader(
            **{name: (m[1] if (m := pattern.search(first_text)) else None) for name, pattern in _HEADER.items()}
        )
        measurements: list[SgsMeasurement] = []
        for page in pdf.pages:
            for table in _page_tables(page):
                measurements.extend(_to_measurements(table))
    return SgsReport(header=header, measurements=tuple(measurements))


class PdfPlumberSgsParser:
    async def parse(self, content: bytes) -> SgsReport:
        return await asyncio.to_thread(parse_sgs_pdf, content)
