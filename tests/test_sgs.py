from dataclasses import replace
from datetime import date
from decimal import Decimal

from src.idp_parser_edge.modules.sgs.adapters.outbound.pdfplumber_parser import parse_ptbr_number, parse_sgs_pdf
from src.idp_parser_edge.modules.sgs.domain.report import (
    CheckStatus,
    ExtractionStatus,
    SgsHeader,
    SgsMeasurement,
    report_date,
)
from src.idp_parser_edge.modules.sgs.domain.validation import SgsValidator

HEADER = SgsHeader(cliente="EDGE", terminal="TSRP", local="SANTOS/SP", data_relatorio="24/11/2026")

VALUES = {
    "methane": "94,7501", "ethane": "4,6863", "propane": "0,3741", "iso_butane": "0,0439",
    "n_butane": "0,0428", "iso_pentane": "0,0039", "n_pentane": "0,0013", "n_hexane": "0,0000",
    "nitrogen": "0,0976", "oxygen": "0,0000", "carbon_dioxide": "0,0000", "total": "100,0000",
    "ghv_volume": "38.596", "wobbe_index": "50.595", "ghv_mass": "55.080", "lng_density": "435,63",
}


def measurement(**overrides: Decimal | None) -> SgsMeasurement:
    values = {k: parse_ptbr_number(v) for k, v in VALUES.items()} | overrides
    return SgsMeasurement(
        titulo="Hoegh Giant Tank 2 - Onboard Quality",
        tank=2,
        data_referencia="13/10/2026",
        values=values,
        lng_density_temperature=Decimal("-159.06"),
        has_quality_metrics=True,
    )


def test_numero_ptbr():
    assert parse_ptbr_number("94,7501") == Decimal("94.7501")
    assert parse_ptbr_number("38.596") == Decimal("38596")
    assert parse_ptbr_number("6272,210") == Decimal("6272.210")


def test_data_relatorio_vem_do_nome_do_arquivo():
    assert report_date("20261124 - Relatório SGS.pdf", date(2026, 1, 1)) == "24/11/2026"
    assert report_date("relatorio.pdf", date(2026, 12, 21)) == "21/12/2026"
    assert report_date("20261399 - invalido.pdf", date(2026, 12, 21)) == "21/12/2026"


def test_medicao_do_relatorio_passa_em_todas_as_validacoes():
    extraction = SgsValidator().validate(HEADER, (measurement(),))
    assert extraction.status is ExtractionStatus.CONCLUSIVA
    assert [c.status for c in extraction.results[0].checks] == [CheckStatus.OK] * 3


def test_densidade_fora_da_tolerancia_vai_para_conferencia():
    extraction = SgsValidator().validate(HEADER, (measurement(lng_density=Decimal("440")),))
    checks = {c.code: c for c in extraction.results[0].checks}
    assert checks["SGS-07"].status is CheckStatus.FALHA
    assert checks["SGS-07"].deviation_pct > 0.5
    assert extraction.status is ExtractionStatus.PARCIAL and not extraction.reliable


def test_componente_ausente_nao_vira_zero():
    extraction = SgsValidator().validate(HEADER, (measurement(ethane=None),))
    statuses = {c.code: c.status for c in extraction.results[0].checks}
    assert statuses == {
        "SGS-02": CheckStatus.NAO_AVALIAVEL,
        "SGS-06": CheckStatus.NAO_AVALIAVEL,
        "SGS-07": CheckStatus.NAO_AVALIAVEL,
    }


def test_soma_divergente_falha():
    extraction = SgsValidator().validate(HEADER, (measurement(total=Decimal("98")),))
    assert extraction.results[0].checks[0].status is CheckStatus.FALHA


def test_tabela_summary_nao_exige_ghv_e_densidade():
    summary = replace(measurement(ghv_mass=None, lng_density=None), has_quality_metrics=False)
    extraction = SgsValidator().validate(HEADER, (summary,))
    assert extraction.status is ExtractionStatus.CONCLUSIVA


def test_pdf_sem_tabela_fica_nao_parcial():
    extraction = SgsValidator().validate(HEADER, ())
    assert extraction.status is ExtractionStatus.NAO_PARCIAL


def test_parser_no_relatorio_de_exemplo(sample_sgs):
    report = parse_sgs_pdf(sample_sgs.read_bytes())
    assert report.header.cliente and report.header.terminal and report.header.local
    assert {m.tank for m in report.measurements} >= {2, 4}
    assert all(m.lng_density_temperature is not None for m in report.measurements if m.has_quality_metrics)
    extraction = SgsValidator().validate(report.header, report.measurements)
    assert extraction.status is ExtractionStatus.CONCLUSIVA, extraction.alerts


def test_writer_grava_cabecalho_grid_e_executa_atividade():
    import asyncio

    import httpx

    from src.idp_parser_edge.modules.sgs.adapters.outbound.se_suite_form_writer import SeSuiteSgsFormWriter
    from src.idp_parser_edge.modules.sgs.config import SgsSettings
    from src.idp_parser_edge.shared.adapters.outbound.se_suite.soap_client import SeSuiteSoapClient, SeSuiteWorkflowApi

    sent = []

    def handler(request):
        sent.append((request.headers["SOAPAction"].split("#")[1], request.content.decode()))
        return httpx.Response(200, content=b"<e:Envelope xmlns:e='http://schemas.xmlsoap.org/soap/envelope/'><e:Body><r><Status>SUCCESS</Status></r></e:Body></e:Envelope>")

    soap = SeSuiteSoapClient(base_url="https://se.x", ws_path="ws", token="t", timeout=5, dry_run=False, transport=httpx.MockTransport(handler))
    settings = SgsSettings(entity_id="sgsform", grid_relationship_id="medicoes", activity_id="ATV-SGS", action_reliable="1", action_unreliable="2")
    extraction = SgsValidator().validate(HEADER, (measurement(), measurement(n_hexane=None)))

    asyncio.run(SeSuiteSgsFormWriter(SeSuiteWorkflowApi(soap), settings, dry_run=False).write("WF-9", extraction))

    assert [name for name, _ in sent] == [
        "editEntityRecord", "clearChildEntityRecord", "newChildEntityRecord", "newChildEntityRecord", "executeActivity",
    ]
    assert "<EntityAttributeValue>parcial</EntityAttributeValue>" in sent[0][1]
    assert "<EntityAttributeID>methane</EntityAttributeID><EntityAttributeValue>94.7501</EntityAttributeValue>" in sent[2][1]
    assert "<EntityAttributeID>n_hexane</EntityAttributeID>" not in sent[3][1]
    assert "<urn:ActionSequence>2</urn:ActionSequence>" in sent[4][1]
