import pytest
import redis
from fastapi.testclient import TestClient
from redis.asyncio import Redis

from src.idp_parser_edge.main import app
from src.idp_parser_edge.shared import dep
from src.idp_parser_edge.shared.adapters.outbound.background_job_queue import BackgroundTaskJobQueue
from src.idp_parser_edge.shared.adapters.outbound.redis_job_repository import RedisJobRepository
from src.idp_parser_edge.shared.application.use_cases.classification_element import ClassificationElementUseCase
from src.idp_parser_edge.shared.application.use_cases.get_job import GetClassificationJobUseCase
from src.idp_parser_edge.shared.application.use_cases.process_job import ProcessClassificationJobUseCase
from src.idp_parser_edge.shared.config import get_settings
from src.idp_parser_edge.shared.domain.document import DocumentFile, DocumentType


class FakeSource:
    async def download(self, workflow_id, document_id):
        if document_id == "quebrado":
            raise ConnectionError("SE fora do ar")
        return DocumentFile(file_name="doc.pdf", content=b"%PDF")


class FakeClassifier:
    async def send_idp_for_return_type_document(self, document):
        return DocumentType.SGS


class FakeStrategy:
    async def extract(self, document, job):
        return "extraido"

    async def submit(self, workflow_id, extraction):
        calls.append(("submit", workflow_id, extraction))


class FakeWorkflow:
    async def route_classification(self, workflow_id, document_type):
        calls.append(("route", workflow_id, document_type.value))

    async def report_failure(self, workflow_id, message, *, route_to_exception):
        calls.append(("failure", workflow_id, route_to_exception))


calls: list = []


@pytest.fixture(scope="module")
def client():
    url = get_settings().redis_url
    try:
        redis.Redis.from_url(url).flushdb()
    except redis.ConnectionError:
        pytest.skip("Redis local não está rodando (task redis)")

    state = {}

    def repository():
        if "repo" not in state:
            state["repo"] = RedisJobRepository(Redis.from_url(url, decode_responses=True), ttl_seconds=600, lock_ttl_seconds=60)
        return state["repo"]

    def processor():
        return ProcessClassificationJobUseCase(
            repository=repository(), lock=repository(), document_source=FakeSource(),
            classifier=FakeClassifier(), strategies={DocumentType.SGS: FakeStrategy()}, workflow=FakeWorkflow(),
        )

    def classification_use_case(background_tasks: dep.BackgroundTasks):
        return ClassificationElementUseCase(repository(), BackgroundTaskJobQueue(background_tasks, processor()))

    app.dependency_overrides[dep.get_classification_use_case] = classification_use_case
    app.dependency_overrides[dep.get_job_use_case] = lambda: GetClassificationJobUseCase(repository())
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _token(client, client_id, client_secret):
    response = client.post("/auth/token", json={"client_id": client_id, "client_secret": client_secret})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture(scope="module")
def admin(client):
    return _token(client, "admin", get_settings().auth_admin_secret.get_secret_value())


def _new_consumer(client, admin, name="SE Suite", **extra):
    response = client.post("/consumers", json={"name": name, **extra}, headers=admin)
    assert response.status_code == 201, response.text
    created = response.json()
    return created, _token(client, created["consumer_id"], created["client_secret"])


@pytest.fixture(scope="module")
def auth(client, admin):
    return _new_consumer(client, admin)[1]


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_token_invalido(client):
    assert client.post("/auth/token", json={"client_id": "admin", "client_secret": "errado"}).status_code == 401
    assert client.post("/auth/token", json={"client_id": "nao-existe", "client_secret": "x"}).status_code == 401
    assert client.post("/idp/process", json={}).status_code == 401
    assert client.get("/idp/jobs/x", headers={"Authorization": "Bearer lixo"}).status_code == 401


def test_fluxo_completo_e_idempotencia(client, auth):
    body = {"workflow_id": "WF-1", "document_id": "DOC-1", "idempotency_key": "k-1"}
    first = client.post("/idp/process", json=body, headers=auth)
    assert first.status_code == 202 and first.json()["job_status"] == "pending"
    job_id = first.json()["job_id"]

    job = client.get(f"/idp/jobs/{job_id}", headers=auth).json()
    assert job["job_status"] == "completed" and job["document_type"] == "sgs"
    assert ("route", "WF-1", "sgs") in calls and ("submit", "WF-1", "extraido") in calls

    again = client.post("/idp/process", json=body, headers=auth)
    assert again.json()["job_id"] == job_id and again.json()["job_status"] == "completed"

    conflict = client.post("/idp/process", json=body | {"document_id": "OUTRO"}, headers=auth)
    assert conflict.status_code == 409


def test_falha_vai_para_excecao_e_reenvio_reprocessa(client, auth):
    body = {"workflow_id": "WF-2", "document_id": "quebrado", "idempotency_key": "k-2"}
    job_id = client.post("/idp/process", json=body, headers=auth).json()["job_id"]
    job = client.get(f"/idp/jobs/{job_id}", headers=auth).json()
    assert job["job_status"] == "failed" and "SE fora do ar" in job["failure_reason"]
    assert ("failure", "WF-2", True) in calls

    retry = client.post("/idp/process", json=body, headers=auth)
    assert retry.json()["job_id"] == job_id


def test_job_inexistente(client, auth):
    assert client.get("/idp/jobs/nao-existe", headers=auth).status_code == 404


def test_cadastro_de_consumers_so_admin(client, admin, auth):
    created, _ = _new_consumer(client, admin, name="Postman", permissions=["idp:read"])
    assert created["permissions"] == ["idp:read"] and created["status"] == "active"
    consumer_id = created["consumer_id"]

    listed = client.get("/consumers", headers=admin).json()
    assert consumer_id in [c["consumer_id"] for c in listed]
    assert all("client_secret" not in c and "secret_hash" not in c for c in listed)
    assert client.get(f"/consumers/{consumer_id}", headers=admin).json()["name"] == "Postman"
    assert client.get("/consumers/nao-existe", headers=admin).status_code == 404

    renamed = client.patch(f"/consumers/{consumer_id}", json={"name": "Postman QA"}, headers=admin)
    assert renamed.json()["name"] == "Postman QA"

    assert client.get("/consumers", headers=auth).status_code == 403
    assert client.post("/idp/process", json={}, headers=admin).status_code == 403


def test_permissao_e_desativacao_valem_na_hora(client, admin):
    created, token = _new_consumer(client, admin, name="Só leitura", permissions=["idp:read"])
    body = {"workflow_id": "WF-9", "document_id": "DOC-9", "idempotency_key": "k-9"}
    assert client.post("/idp/process", json=body, headers=token).status_code == 403

    client.patch(f"/consumers/{created['consumer_id']}", json={"status": "inactive"}, headers=admin)
    assert client.get("/idp/jobs/x", headers=token).status_code == 401
    secret = {"client_id": created["consumer_id"], "client_secret": created["client_secret"]}
    assert client.post("/auth/token", json=secret).status_code == 401


def test_jobs_e_idempotencia_sao_por_consumer(client, admin, auth):
    _, other = _new_consumer(client, admin, name="Outro sistema")
    body = {"workflow_id": "WF-3", "document_id": "DOC-3", "idempotency_key": "mesma-chave"}

    mine = client.post("/idp/process", json=body, headers=auth).json()["job_id"]
    theirs = client.post("/idp/process", json=body | {"document_id": "DOC-OUTRO"}, headers=other)
    assert theirs.status_code == 202 and theirs.json()["job_id"] != mine

    assert client.get(f"/idp/jobs/{mine}", headers=other).status_code == 404
    assert client.get(f"/idp/jobs/{mine}", headers=auth).status_code == 200
