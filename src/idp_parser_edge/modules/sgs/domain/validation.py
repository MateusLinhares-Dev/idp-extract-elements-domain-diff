import json
import math
from bisect import bisect_right
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from src.idp_parser_edge.modules.sgs.domain.report import (
    COMPONENTS,
    CheckResult,
    CheckStatus,
    ExtractionStatus,
    MeasurementResult,
    SgsExtraction,
    SgsHeader,
    SgsMeasurement,
)

_REFERENCES = Path(__file__).resolve().parent.parent / "references"


@dataclass(frozen=True, slots=True)
class ReferenceData:
    molecular_weight: dict[str, float]
    gross_calorific_value: dict[str, float]
    volume_temperatures_k: tuple[float, ...]
    molar_volume: dict[str, tuple[float, ...]]
    k_temperatures_k: tuple[float, ...]
    k_molecular_weights: tuple[float, ...]
    k1: tuple[tuple[float, ...], ...]
    k2: tuple[tuple[float, ...], ...]
    max_deviation_pct: float
    expected_total: float
    kelvin_offset: float
    nitrogen_denominator: float
    limits: dict[str, float]
    table_limits: dict[str, float]


@cache
def load_reference_data() -> ReferenceData:
    def read(name: str) -> dict:
        return json.loads((_REFERENCES / name).read_text(encoding="utf-8"))

    molecular = read("molecular_properties.json")
    volumes = read("molar_volumes.json")
    k1 = read("correction_factor_k1.json")
    k2 = read("correction_factor_k2.json")
    policy = read("validation_policy.json")

    density_policy = policy["checks"]["lng_density"]
    combustion_temp = str(policy["checks"]["ghv_mass"]["combustion_reference_temperature_c"])

    molar_volume = {name: tuple(values) for name, values in volumes["components"].items()}
    for alias, source in volumes["component_volume_aliases"].items():
        molar_volume[alias] = molar_volume[source]

    def k_table(data: dict) -> tuple[tuple[float, ...], ...]:
        multiplier = data["table_values_multiplier"]
        return tuple(tuple(v / multiplier for v in row) for row in data["values"])

    return ReferenceData(
        molecular_weight={k: v["molecular_weight"] for k, v in molecular["components"].items()},
        gross_calorific_value={
            k: v["gross_calorific_value"][combustion_temp] for k, v in molecular["components"].items()
        },
        volume_temperatures_k=tuple(volumes["temperatures_k"]),
        molar_volume=molar_volume,
        k_temperatures_k=tuple(k1["temperatures_k"]),
        k_molecular_weights=tuple(k1["molecular_weights_g_mol"]),
        k1=k_table(k1),
        k2=k_table(k2),
        max_deviation_pct=policy["max_relative_deviation_pct"],
        expected_total=policy["checks"]["composition"]["expected_total_mol_pct"],
        kelvin_offset=density_policy["kelvin_offset"],
        nitrogen_denominator=density_policy["nitrogen_correction_denominator"],
        limits=density_policy["method_limits"],
        table_limits=density_policy["reference_table_limits"],
    )


def deviation_pct(calculated: float, extracted: float) -> float:
    return abs(calculated - extracted) / abs(extracted) * 100


def _interpolate(xs: tuple[float, ...], ys: tuple[float, ...], x: float) -> float:
    if not xs[0] <= x <= xs[-1]:
        raise ValueError(f"{x:.2f} fora da tabela [{xs[0]}, {xs[-1]}]")
    i = min(bisect_right(xs, x), len(xs) - 1)
    x0, x1 = xs[i - 1], xs[i]
    return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - x0) / (x1 - x0)


def _bilinear(rows: tuple[float, ...], cols: tuple[float, ...], table: tuple[tuple[float, ...], ...], row: float, col: float) -> float:
    by_row = tuple(_interpolate(cols, line, col) for line in table)
    return _interpolate(rows, by_row, row)


def _fractions(measurement: SgsMeasurement) -> dict[str, float] | None:
    raw = {c: measurement.value(c) for c in COMPONENTS}
    if any(v is None for v in raw.values()):
        return None
    total = sum(float(v) for v in raw.values() if v is not None)
    if total <= 0:
        return None
    return {c: float(v) / total for c, v in raw.items() if v is not None}


class SgsValidator:
    def __init__(self, references: ReferenceData | None = None) -> None:
        self._ref = references or load_reference_data()

    def validate(self, header: SgsHeader, measurements: tuple[SgsMeasurement, ...]) -> SgsExtraction:
        results = tuple(
            MeasurementResult(
                measurement=m,
                checks=(self.check_composition(m), self.check_ghv_mass(m), self.check_lng_density(m)),
            )
            for m in measurements
        )

        alerts: list[str] = []
        missing_header = [name for name in ("cliente", "terminal", "local") if not getattr(header, name)]
        if missing_header:
            alerts.append(f"Cabeçalho sem: {', '.join(missing_header)}")
        for result in results:
            if not result.reliable:
                m = result.measurement
                alerts.append(f"Tanque {m.tank} {m.data_referencia} ({m.titulo}): {result.summary()}")

        if not results:
            status = ExtractionStatus.NAO_PARCIAL
            alerts.insert(0, "Nenhuma tabela de tanque encontrada no PDF")
        elif alerts:
            status = ExtractionStatus.PARCIAL
        else:
            status = ExtractionStatus.CONCLUSIVA
        return SgsExtraction(header=header, results=results, status=status, alerts=tuple(alerts))

    def check_composition(self, m: SgsMeasurement) -> CheckResult:
        code = "SGS-02"
        missing = [c for c in COMPONENTS if m.value(c) is None]
        total = m.value("total")
        if missing or total is None:
            return CheckResult(code=code, status=CheckStatus.NAO_AVALIAVEL, message=f"ausente: {', '.join(missing or ['total'])}")

        values = [float(m.value(c) or 0) for c in COMPONENTS]
        if any(v < 0 or v > 100 or not math.isfinite(v) for v in values):
            return CheckResult(code=code, status=CheckStatus.FALHA, message="componente fora de 0–100 mol%")
        if float(total) <= 0:
            return CheckResult(code=code, status=CheckStatus.NAO_AVALIAVEL, message="total nulo ou zero")

        soma = sum(values)
        vs_total = deviation_pct(soma, float(total))
        vs_expected = deviation_pct(soma, self._ref.expected_total)
        worst = max(vs_total, vs_expected)
        if worst > self._ref.max_deviation_pct:
            return CheckResult(
                code=code,
                status=CheckStatus.FALHA,
                message=f"soma {soma:.4f} x total {float(total):.4f} (desvio {worst:.3f}%)",
                calculated=soma,
                deviation_pct=worst,
            )
        return CheckResult(code=code, status=CheckStatus.OK, message="ok", calculated=soma, deviation_pct=worst)

    def check_ghv_mass(self, m: SgsMeasurement) -> CheckResult:
        code = "SGS-06"
        if not m.has_quality_metrics:
            return CheckResult(code=code, status=CheckStatus.NAO_APLICAVEL, message="tabela sem propriedades de qualidade")
        extracted = m.value("ghv_mass")
        x = _fractions(m)
        if extracted is None or float(extracted) <= 0 or x is None:
            return CheckResult(code=code, status=CheckStatus.NAO_AVALIAVEL, message="GHV Mass ou composição ausente")

        ref = self._ref
        energy = sum(x[c] * ref.gross_calorific_value[c] for c in COMPONENTS)
        mass = sum(x[c] * ref.molecular_weight[c] for c in COMPONENTS)
        calculated = 1000 * energy / mass
        return self._compare(code, calculated, float(extracted), "kJ/kg")

    def check_lng_density(self, m: SgsMeasurement) -> CheckResult:
        code = "SGS-07"
        if not m.has_quality_metrics:
            return CheckResult(code=code, status=CheckStatus.NAO_APLICAVEL, message="tabela sem propriedades de qualidade")
        extracted = m.value("lng_density")
        x = _fractions(m)
        if extracted is None or float(extracted) <= 0 or x is None:
            return CheckResult(code=code, status=CheckStatus.NAO_AVALIAVEL, message="LNG Density ou composição ausente")
        if m.lng_density_temperature is None:
            return CheckResult(code=code, status=CheckStatus.NAO_AVALIAVEL, message="temperatura do GNL ausente")

        ref = self._ref
        temperature_k = float(m.lng_density_temperature) + ref.kelvin_offset
        pct = {c: v * 100 for c, v in x.items()}
        limits = ref.limits
        out_of_method = (
            pct["methane"] <= limits["methane_min_mol_pct_exclusive"]
            or pct["iso_butane"] + pct["n_butane"] >= limits["total_butane_max_mol_pct_exclusive"]
            or pct["iso_pentane"] + pct["n_pentane"] >= limits["total_pentane_max_mol_pct_exclusive"]
            or pct["nitrogen"] >= limits["nitrogen_max_mol_pct_exclusive"]
            or temperature_k >= limits["temperature_max_k_exclusive"]
        )
        if out_of_method:
            return CheckResult(code=code, status=CheckStatus.NAO_AVALIAVEL, message=f"fora dos limites do método (T={temperature_k:.2f} K)")

        m_mix = sum(x[c] * ref.molecular_weight[c] for c in COMPONENTS)
        try:
            v_ideal = sum(
                x[c] * _interpolate(ref.volume_temperatures_k, ref.molar_volume[c], temperature_k) for c in COMPONENTS
            )
            k1 = _bilinear(ref.k_molecular_weights, ref.k_temperatures_k, ref.k1, m_mix, temperature_k)
            k2 = _bilinear(ref.k_molecular_weights, ref.k_temperatures_k, ref.k2, m_mix, temperature_k)
        except ValueError as error:
            return CheckResult(code=code, status=CheckStatus.NAO_AVALIAVEL, message=f"fora das tabelas GIIGNL: {error}")

        v_mix = v_ideal - (k1 + (k2 - k1) * (x["nitrogen"] / ref.nitrogen_denominator)) * x["methane"]
        if v_mix <= 0:
            return CheckResult(code=code, status=CheckStatus.NAO_AVALIAVEL, message="volume molar corrigido não positivo")
        return self._compare(code, m_mix / v_mix, float(extracted), "kg/m³")

    def _compare(self, code: str, calculated: float, extracted: float, unit: str) -> CheckResult:
        deviation = deviation_pct(calculated, extracted)
        ok = deviation <= self._ref.max_deviation_pct
        return CheckResult(
            code=code,
            status=CheckStatus.OK if ok else CheckStatus.FALHA,
            message="ok" if ok else f"calculado {calculated:.2f} x relatório {extracted:.2f} {unit} (desvio {deviation:.3f}%)",
            calculated=calculated,
            deviation_pct=deviation,
        )
