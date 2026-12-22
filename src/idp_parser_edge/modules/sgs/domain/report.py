import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

COMPONENTS: tuple[str, ...] = (
    "methane",
    "ethane",
    "propane",
    "iso_butane",
    "n_butane",
    "iso_pentane",
    "n_pentane",
    "n_hexane",
    "nitrogen",
    "oxygen",
    "carbon_dioxide",
)
QUALITY_FIELDS: tuple[str, ...] = ("total", "ghv_volume", "wobbe_index", "ghv_mass", "lng_density")
GRID_VALUE_FIELDS: tuple[str, ...] = COMPONENTS + QUALITY_FIELDS


@dataclass(frozen=True, slots=True, kw_only=True)
class SgsHeader:
    cliente: str | None
    terminal: str | None
    local: str | None
    data_relatorio: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class SgsMeasurement:
    titulo: str
    tank: int
    data_referencia: str
    values: Mapping[str, Decimal | None]
    lng_density_temperature: Decimal | None
    has_quality_metrics: bool

    def value(self, field: str) -> Decimal | None:
        return self.values.get(field)


@dataclass(frozen=True, slots=True, kw_only=True)
class SgsReport:
    header: SgsHeader
    measurements: tuple[SgsMeasurement, ...]


class CheckStatus(StrEnum):
    OK = "ok"
    FALHA = "falha"
    NAO_AVALIAVEL = "nao_avaliavel"
    NAO_APLICAVEL = "nao_aplicavel"


@dataclass(frozen=True, slots=True, kw_only=True)
class CheckResult:
    code: str
    status: CheckStatus
    message: str
    calculated: float | None = None
    deviation_pct: float | None = None

    @property
    def passed(self) -> bool:
        return self.status in (CheckStatus.OK, CheckStatus.NAO_APLICAVEL)


@dataclass(frozen=True, slots=True, kw_only=True)
class MeasurementResult:
    measurement: SgsMeasurement
    checks: tuple[CheckResult, ...]

    @property
    def reliable(self) -> bool:
        return all(check.passed for check in self.checks)

    def summary(self) -> str:
        problems = [f"{c.code}: {c.message}" for c in self.checks if not c.passed]
        return "ok" if not problems else "; ".join(problems)


class ExtractionStatus(StrEnum):
    CONCLUSIVA = "conclusiva"
    PARCIAL = "parcial"
    NAO_PARCIAL = "nao_parcial"


@dataclass(frozen=True, slots=True, kw_only=True)
class SgsExtraction:
    header: SgsHeader
    results: tuple[MeasurementResult, ...]
    status: ExtractionStatus
    alerts: tuple[str, ...]

    @property
    def reliable(self) -> bool:
        return self.status is ExtractionStatus.CONCLUSIVA


_FILE_DATE = re.compile(r"^\s*(\d{4})(\d{2})(\d{2})")


def report_date(file_name: str, fallback: date) -> str:
    match = _FILE_DATE.match(file_name)
    if match:
        try:
            return date(int(match[1]), int(match[2]), int(match[3])).strftime("%d/%m/%Y")
        except ValueError:
            pass
    return fallback.strftime("%d/%m/%Y")
