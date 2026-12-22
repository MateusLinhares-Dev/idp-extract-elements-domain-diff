import json
import sys
from dataclasses import asdict, replace
from datetime import date
from pathlib import Path

from src.idp_parser_edge.modules.sgs.adapters.outbound.pdfplumber_parser import parse_sgs_pdf
from src.idp_parser_edge.modules.sgs.domain.report import report_date
from src.idp_parser_edge.modules.sgs.domain.validation import SgsValidator


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    path = Path(sys.argv[1])
    report = parse_sgs_pdf(path.read_bytes())
    header = replace(report.header, data_relatorio=report_date(path.name, date.today()))
    extraction = SgsValidator().validate(header, report.measurements)

    if "--json" in sys.argv:
        grid = [
            {
                "titulo": r.measurement.titulo,
                "tank": r.measurement.tank,
                "data_referencia": r.measurement.data_referencia,
                **{k: None if v is None else str(v) for k, v in r.measurement.values.items()},
                "lng_density_temperature": None
                if r.measurement.lng_density_temperature is None
                else str(r.measurement.lng_density_temperature),
                "validacao": r.summary(),
            }
            for r in extraction.results
        ]
        output = {
            "cabecalho": asdict(header),
            "status": extraction.status.value,
            "alertas": list(extraction.alerts),
            "grid": grid,
        }
        print(json.dumps(output, ensure_ascii=False, indent=2))
        return

    print(
        f"cliente={header.cliente} | terminal={header.terminal} | local={header.local} "
        f"| data_relatorio={header.data_relatorio}"
    )
    print(f"status={extraction.status.value} confiável={extraction.reliable} medições={len(extraction.results)}")
    for result in extraction.results:
        m = result.measurement
        checks = " ".join(
            f"{c.code}={c.status.value}" + (f"({c.deviation_pct:.3f}%)" if c.deviation_pct is not None else "")
            for c in result.checks
        )
        print(f"  tanque {m.tank} {m.data_referencia:<10} {m.titulo[:40]:<40} {checks}")
    for alert in extraction.alerts:
        print(f"  ALERTA: {alert}")


if __name__ == "__main__":
    main()
