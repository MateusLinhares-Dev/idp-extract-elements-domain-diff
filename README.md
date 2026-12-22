# EDGE IDP

Serviço que recebe a chamada do SE Suite, baixa o anexo, classifica (SGS / BF / TP) com Claude no Amazon Bedrock,
roteia o workflow e, no caso do SGS, extrai e valida o PDF e grava cabeçalho + GRID no formulário.

```
Admin
  └─ POST /consumers ─► client_id + client_secret do SE Suite (uma vez)

SE Suite (atividade de sistema)
  └─ POST /auth/token (client_id + client_secret) ─► token
  └─ POST /idp/process ─► 202 pending + job_id
        └─ (background local | SNS → Lambda worker na AWS)
             1. baixa o anexo (dc_ws downloadEletronicFile)
             2. classifica no Bedrock (sgs | bf | tp)
             3. extrai + valida (modules/sgs: pdfplumber, SGS-02/06/07/08)
             4. executa a atividade de classificação com a ação do ramo
             5. SGS: grava cabeçalho + GRID e executa a atividade do SGS (confiável / falta de confiabilidade)
        erro → grava o motivo no campo de log e executa a ação de exceção
  └─ GET /idp/jobs/{job_id} ─► status
```

## Estrutura

| Pasta | O quê |
|---|---|
| `src/idp_parser_edge/shared` | Core: API, jobs, idempotência, lock, Redis, SNS, SE Suite (SOAP), Bedrock |
| `src/idp_parser_edge/modules/consumers` | Consumers: cadastro (admin), `/auth/token`, permissões das rotas |
| `src/idp_parser_edge/modules/sgs` | Domínio SGS: parser pdfplumber, validações, gravação no formulário/GRID |
| `src/idp_parser_edge/modules/tp` (e o módulo do BF) | TP e BF: entram como estratégias, igual ao SGS |
| `infra/terraform` | API Gateway + Lambdas na VPC, SNS, DLQ, ElastiCache, alarmes |
| `scripts` | Comandos de apoio (taskipy) |

## Rodar local

Requisitos: Python 3.14, Poetry, Docker, AWS CLI v2 (para o SSO) e, para expor na internet, `cloudflared`.

```bash
poetry install
cp .env.example .env
poetry run task secret          # rode 2x: um valor para AUTH_SECRET e outro para AUTH_ADMIN_SECRET
# preencha no .env: AUTH_SECRET, AUTH_ADMIN_SECRET, AWS_PROFILE, SE_TOKEN, SE_USER_ID
poetry run task redis           # Redis local no Docker
poetry run task sso             # login AWS SSO (Bedrock)
poetry run task dev             # http://localhost:8000/docs
poetry run task consumer "SE Suite - teste"   # em outro terminal: credenciais para a colega
```

`SE_DRY_RUN=true` (padrão) baixa o documento de verdade, mas **não grava nada no SE**: as chamadas de escrita só aparecem
no log. Desligue quando os IDs das atividades/campos estiverem combinados.

### Comandos (`poetry run task --list`)

| Comando | Para quê |
|---|---|
| `task redis` | Sobe o Redis local |
| `task dev` | API com reload (só na sua máquina) |
| `task serve` | API na rede local: a colega acessa `http://SEU_IP:8000` |
| `task tunnel` | URL https pública temporária, para o SE Suite (nuvem) chamar sua máquina |
| `task secret` | Gera um segredo |
| `task consumer "Nome"` | Cadastra um consumer e mostra `client_id` / `client_secret` |
| `task token` | Token do admin (ou `task token <client_id> <client_secret>`) |
| `task sso` | `aws sso login` com o perfil do `.env` |
| `task classify arquivo.pdf` | Testa a classificação no Bedrock com um arquivo local |
| `task sgs arquivo.pdf [--json]` | Testa parser + validações SGS num PDF local (sem SE e sem AWS) |
| `task test` | Testes (precisa do `task redis`) |
| `task package` | Gera `build/lambda.zip` |
| `task tf_init` / `tf_plan` / `tf_apply` / `deploy` | Terraform |

> O SE Suite do cliente está na nuvem (edge-test.softexpert.com), então para ele chamar a sua máquina use
> `task serve` + `task tunnel` e passe a URL `https://....trycloudflare.com` para a colega. Para testes com
> Postman/curl na mesma rede, `task serve` basta.

## Autenticação

Três papéis:

- **`AUTH_SECRET`** (`.env`): chave com que a API assina os tokens. Ninguém de fora usa.
- **Admin**: `client_id` = `admin`, `client_secret` = `AUTH_ADMIN_SECRET` do `.env`. Só serve para gerenciar consumers.
- **Consumer**: quem chama a API (ex.: o SE Suite). Cada um tem o próprio `client_id`/`client_secret`, criado pelo admin
  em `POST /consumers`, e só enxerga os próprios jobs.

### 1. Admin cadastra o consumer (uma vez)

```bash
poetry run task consumer "SE Suite - teste"
# client_id:     3f9a1c0e7b2d4a6f
# client_secret: Xk2...   ← aparece só agora; o servidor guarda só o hash
```

Pela API: pegue o token do admin (`task token`) e chame:

| Método | Rota | Corpo |
|---|---|---|
| `POST` | `/consumers` | `{"name": "SE Suite", "permissions": ["idp:process", "idp:read"]}` (permissões opcionais) → `201` com `client_secret` |
| `GET` | `/consumers` | lista |
| `GET` | `/consumers/{id}` | um consumer |
| `PATCH` | `/consumers/{id}` | `{"status": "inactive"}` bloqueia na hora; também `name`, `permissions` |

Permissões: `idp:process` (`POST /idp/process`), `idp:read` (`GET /idp/jobs/{id}`), `consumers:admin` (`/consumers`).
Perdeu o `client_secret`? Crie outro consumer e desative o antigo.

### 2. Consumer pega o token (vale `AUTH_TOKEN_TTL_MINUTES`, padrão 60 min)

```bash
curl -X POST $URL/auth/token -H 'content-type: application/json' \
  -d '{"client_id": "3f9a1c0e7b2d4a6f", "client_secret": "<segredo>"}'
# {"access_token": "eyJ...", "token_type": "bearer", "expires_in": 3600}
```

### 3. Consumer chama `/idp/*` com `Authorization: Bearer <access_token>`

`401`: sem token, token expirado ou consumer desativado (pegue outro token). `403`: sem a permissão da rota.

## Contrato da API

### `POST /idp/process` → `202`

```json
{ "workflow_id": "WF-000123", "document_id": "DOC-456", "idempotency_key": "WF-000123-anexo-1" }
```

- `document_id`: iddocument do anexo no SE (usado no `downloadEletronicFile`).
- `idempotency_key`: vale por consumer. Mesma chave + mesmo conteúdo devolve o mesmo job (não reprocessa). Mesma chave com outro
  `workflow_id`/`document_id` dá `409`. Se o job tinha falhado, reenviar a mesma chave reprocessa.

Resposta (também é a do `GET /idp/jobs/{job_id}`):

```json
{
  "job_id": "WF-000123-5f0c...",
  "workflow_id": "WF-000123",
  "document_id": "DOC-456",
  "idempotency_key": "WF-000123-anexo-1",
  "started_at": "2026-12-21",
  "document_classification": "unclassified | classified",
  "job_status": "pending | processing | completed | failed",
  "document_type": "sgs | bf | tp | null",
  "failure_reason": ""
}
```

### `GET /idp/jobs/{job_id}` → `200` / `404` (job de outro consumer também dá `404`)
### `GET /health` → `200 {"status": "ok"}` (sem token)

Erros: `401` token, `403` permissão, `409` idempotência, `422` corpo inválido, `404` job inexistente.

## O que configurar no SE Suite

| Variável | O que é |
|---|---|
| `SE_CLASSIFICATION_ACTIVITY_ID` | ID da atividade "Classificação de documento" |
| `SE_ACTION_SGS` / `_BF` / `_TP` | ActionSequence de cada ramo do gateway "Tipo de documento" |
| `SE_ACTION_EXCEPTION` | ActionSequence que leva para a atividade de exceção |
| `SE_FORM_ENTITY_ID` / `SE_LOG_ATTRIBUTE_ID` | Formulário do processo e campo onde gravamos o erro |
| `SGS_ENTITY_ID` / `SGS_GRID_RELATIONSHIP_ID` | Formulário do SGS e relacionamento da GRID de medições |
| `SGS_ACTIVITY_ID` | Atividade "Extração do layout" do ramo SGS |
| `SGS_ACTION_RELIABLE` / `SGS_ACTION_UNRELIABLE` | Ação quando todas as validações passam / quando falta confiabilidade |

Campos do SGS: os IDs no SE devem ser as chaves da spec (se forem diferentes, mapeie em `SGS_FIELD_IDS`).

- Cabeçalho: `cliente`, `terminal`, `local`, `data_relatorio`, `status_extracao` (conclusiva / parcial / nao_parcial), `alertas`
- GRID: `titulo`, `tank`, `data_referencia`, `methane`, `ethane`, `propane`, `iso_butane`, `n_butane`, `iso_pentane`,
  `n_pentane`, `n_hexane`, `nitrogen`, `oxygen`, `carbon_dioxide`, `total`, `ghv_volume`, `wobbe_index`, `ghv_mass`,
  `lng_density`, `lng_density_temperature`, `validacao`

Valor ausente no PDF não é enviado (não vira zero, SGS-04). A GRID é limpa antes de gravar, então reprocessar não duplica linhas.

## Deploy na AWS

```bash
cp infra/terraform/terraform.tfvars.example infra/terraform/terraform.tfvars   # vpc_id, subnets privadas com NAT, perfil SSO
poetry run task sso
poetry run task package
poetry run task tf_init
poetry run task tf_plan
poetry run task tf_apply
aws secretsmanager put-secret-value --profile <perfil> --secret-id edge-idp-dev/app \
  --secret-string '{"AUTH_SECRET":"...","AUTH_ADMIN_SECRET":"...","SE_TOKEN":"..."}'
```

Cria: API Gateway HTTP → Lambda API (na VPC) → SNS → Lambda worker (na VPC, 2 retentativas, DLQ em SQS),
ElastiCache Redis com TLS, Secrets Manager, logs com retenção de 30 dias e alarmes por e-mail (jobs com falha,
erros/timeout da worker, DLQ, 5xx da API). O modelo Claude Opus 5.5 precisa estar liberado em
**Bedrock → Model access** na conta.

## Pendências

- `getTableRecord`: o envelope não está documentado. Só é usado se `SE_FILE_TABLE_ID` estiver preenchido; por padrão o `document_id` já é o iddocument.
- Formato decimal esperado pelo SE nos campos numéricos (`SGS_DECIMAL_SEPARATOR`, padrão `.`).
- Significado de "não parcial" (SGS-04): hoje = nenhuma tabela extraída.
- BF e TP: classificação pronta; a extração entra como módulo em `modules/` (registrado em `shared/dep.py`). Até lá, esses documentos vão para a exceção.
- Consumers ficam no Redis sem expiração (a spec deixa o armazenamento durável em aberto). No Redis local do Docker eles
  sobrevivem a `docker stop`/`start`, mas somem se o container for apagado. No ElastiCache não há backup configurado.
