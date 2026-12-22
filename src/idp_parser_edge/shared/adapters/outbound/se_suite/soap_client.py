import logging
import time
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from dataclasses import dataclass
from xml.sax.saxutils import escape

import httpx

logger = logging.getLogger(__name__)

type SoapValue = str | Sequence[SoapParam] | None
type SoapParam = tuple[str, SoapValue]


@dataclass(frozen=True, slots=True)
class SoapService:
    file: str
    namespace: str


WORKFLOW = SoapService("wf_ws.php", "urn:workflow")
FORM = SoapService("fm_ws.php", "urn:form")
DOCUMENT = SoapService("dc_ws.php", "urn:document")


class SeSuiteError(Exception):
    pass


def local_name(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def find_text(element: ET.Element, name: str) -> str | None:
    for child in element.iter():
        if local_name(child) == name:
            return (child.text or "").strip()
    return None


def _render(params: Sequence[SoapParam]) -> str:
    parts: list[str] = []
    for name, value in params:
        if value is None:
            continue
        inner = escape(value) if isinstance(value, str) else _render(value)
        parts.append(f"<{name}>{inner}</{name}>")
    return "".join(parts)


class SeSuiteSoapClient:
    def __init__(
        self,
        *,
        base_url: str,
        ws_path: str,
        token: str,
        timeout: float,
        dry_run: bool,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._endpoint = f"{base_url.rstrip('/')}/{ws_path.strip('/')}"
        self._token = token
        self._timeout = timeout
        self._dry_run = dry_run
        self._transport = transport
        self._http: httpx.AsyncClient | None = None

    def _client(self) -> httpx.AsyncClient:
        if self._http is None:
            if not self._endpoint.startswith("https://") or not self._token:
                raise SeSuiteError("SE_BASE_URL (https) e SE_TOKEN precisam estar configurados")
            self._http = httpx.AsyncClient(
                timeout=self._timeout,
                transport=self._transport or httpx.AsyncHTTPTransport(retries=2),
            )
        return self._http

    async def call(
        self,
        service: SoapService,
        function: str,
        params: Sequence[SoapParam],
        *,
        writes: bool,
    ) -> ET.Element | None:
        if writes and self._dry_run:
            logger.info("[SE dry-run] %s#%s não enviado", service.namespace, function)
            return None

        envelope = (
            '<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" '
            f'xmlns:urn="{service.namespace}"><soapenv:Header/><soapenv:Body>'
            f"<urn:{function}>{_render(params)}</urn:{function}>"
            "</soapenv:Body></soapenv:Envelope>"
        )
        started = time.perf_counter()
        response = await self._client().post(
            f"{self._endpoint}/{service.file}",
            content=envelope.encode("utf-8"),
            headers={
                "Content-Type": "text/xml; charset=utf-8",
                "SOAPAction": f"{service.namespace}#{function}",
                "Authorization": self._token,
            },
        )
        elapsed_ms = (time.perf_counter() - started) * 1000
        logger.info("SE %s#%s http=%s %.0fms", service.namespace, function, response.status_code, elapsed_ms)

        try:
            root = ET.fromstring(response.content)
        except ET.ParseError as error:
            raise SeSuiteError(f"{function}: resposta não é XML (HTTP {response.status_code})") from error

        fault = next((el for el in root.iter() if local_name(el) == "Fault"), None)
        if fault is not None:
            raise SeSuiteError(f"{function}: SOAP Fault {find_text(fault, 'faultstring') or ''}".strip())
        if response.status_code >= 400:
            raise SeSuiteError(f"{function}: HTTP {response.status_code}")

        body = next((el for el in root.iter() if local_name(el) == "Body"), None)
        result = next(iter(body), None) if body is not None else None
        if result is None:
            raise SeSuiteError(f"{function}: resposta sem corpo")

        status = find_text(result, "Status")
        if status and status.upper() != "SUCCESS":
            code = find_text(result, "Code") or ""
            detail = find_text(result, "Detail") or ""
            raise SeSuiteError(f"{function}: {status} {code} {detail}".strip())
        return result

    async def aclose(self) -> None:
        if self._http is not None:
            await self._http.aclose()


class SeSuiteWorkflowApi:
    def __init__(self, soap: SeSuiteSoapClient, *, user_id: str = "") -> None:
        self._soap = soap
        self._user_id = user_id or None

    async def execute_activity(self, workflow_id: str, activity_id: str, action_sequence: str) -> None:
        await self._soap.call(
            WORKFLOW,
            "executeActivity",
            [
                ("urn:WorkflowID", workflow_id),
                ("urn:ActivityID", activity_id),
                ("urn:ActionSequence", action_sequence),
                ("urn:UserID", self._user_id),
            ],
            writes=True,
        )

    async def edit_entity_record(self, workflow_id: str, entity_id: str, attributes: dict[str, str]) -> None:
        await self._soap.call(
            WORKFLOW,
            "editEntityRecord",
            [
                ("urn:WorkflowID", workflow_id),
                ("urn:EntityID", entity_id),
                ("urn:EntityAttributeList", _attribute_list(attributes)),
            ],
            writes=True,
        )

    async def clear_child_entity_records(self, workflow_id: str, main_entity_id: str, relationship_id: str) -> None:
        await self._soap.call(
            WORKFLOW,
            "clearChildEntityRecord",
            [
                ("urn:WorkflowID", workflow_id),
                ("urn:MainEntityID", main_entity_id),
                ("urn:ChildRelationshipID", relationship_id),
            ],
            writes=True,
        )

    async def new_child_entity_record(
        self, workflow_id: str, main_entity_id: str, relationship_id: str, attributes: dict[str, str]
    ) -> None:
        await self._soap.call(
            WORKFLOW,
            "newChildEntityRecord",
            [
                ("urn:WorkflowID", workflow_id),
                ("urn:MainEntityID", main_entity_id),
                ("urn:ChildRelationshipID", relationship_id),
                ("urn:EntityAttributeList", _attribute_list(attributes)),
            ],
            writes=True,
        )


def _attribute_list(attributes: dict[str, str]) -> list[SoapParam]:
    return [
        ("urn:EntityAttribute", [("EntityAttributeID", key), ("EntityAttributeValue", value)])
        for key, value in attributes.items()
    ]
