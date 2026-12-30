# Fluxo de Caixa (CQRS)

Sistema de fluxo de caixa com separação entre escrita e leitura, persistência em
PostgreSQL e mensageria Kafka. Este README descreve **apenas o que está
implementado no repositório hoje**; o que ainda não existe está na seção
[Roadmap](#roadmap).

## O que existe hoje

| Componente | Estado | O que faz de fato |
|---|---|---|
| **CashFlow · Lançamentos** (`repos/lancamentos`) | Implementado | `POST /lancamentos` com validação (`jakarta.validation`), grava `lancamento` + `outbox_event` na mesma transação (Transactional Outbox) e publica `lancamento.criado` via relay in-process (`@Scheduled`, `FOR UPDATE SKIP LOCKED`, at-least-once) |
| **CashFlow · Consolidado** (`repos/consolidado`) | Esqueleto | Aplicação Spring Boot com Actuator (`/actuator/health`) e logging JSON. **Ainda não consome eventos**, não tem Inbox/projeção nem `GET /consolidado` |
| **PostgreSQL 16** | Implementado | Instância única com schemas `lancamentos` e `consolidado` criados por `postgres/init.sql` (ADR-0013) |
| **Kafka (KRaft)** | Implementado | Broker local no compose; tópico `lancamento.criado` publicado pelo serviço A |
| **Structurizr** | Implementado | Modelo C4 em `workspace.dsl`, servido em `http://localhost:8089` |
| **Observabilidade (logging)** | Implementado | Logs estruturados em JSON (`logback-spring.xml`), `correlationId` em MDC (`CorrelationIdFilter`) e mascaramento de dados sensíveis (`SensitiveDataMasker`) nos dois serviços |
| **Contrato de evento (CDC)** | Implementado | Teste de contrato do evento `lancamento.criado` com `schemaVersion: 1` (Spring Cloud Contract no lado A e teste *tolerant reader* no lado B) |
| **Testes** | Implementado | Unitários + integração (Testcontainers PostgreSQL; pulados se não houver Docker) por serviço, com gate JaCoCo ≥ 80% no `verify` |
| **CI** | Implementado | `analysis.yml` (gitleaks + CodeQL em PR → `dev`), `dependabot.yml` (Dependency Review em PR → `dev`) + `.github/dependabot.yml` (version updates), `quality.yml` (testes + cobertura A e B em PR → `master`/`dev`), `infra.yml` (Terraform `fmt`/`validate` + Trivy + checkov, sem `apply`) |
| **IaC (Terraform)** | Declarado, não aplicado | `repos/infra/` descreve a arquitetura alvo em AWS (VPC, ECS Fargate, RDS, MSK Serverless, KMS, IAM, schedulers de custo). Não há conta AWS real nem `apply` |
| **ADRs** | Implementado | Decisões em `docs/adrs/` (MADR 0001–0017) |

### API implementada

`POST /lancamentos` — cria um lançamento (HTTP `201 Created` com header `Location`).
Corpo JSON:

```bash
curl -i -X POST http://localhost:8080/lancamentos \
  -H 'Content-Type: application/json' \
  -d '{
    "tipo": "ENTRADA",
    "valor": 100.00,
    "data": "2026-12-29T10:00:00-03:00",
    "descricao": "Salário"
  }'
```

- `tipo`: `ENTRADA` ou `SAIDA`; `valor` > 0; `data` em ISO-8601 com offset;
  `descricao` não vazia. Violação retorna HTTP `400`.
- O lançamento e o evento de outbox são gravados na mesma transação JDBI; o relay
  publica no tópico Kafka `lancamento.criado`.

> O serviço **Consolidado** ainda não expõe `GET /consolidado`. Ver [Roadmap](#roadmap).

## Execução local

Pré-requisitos: Docker + Docker Compose. O ambiente sobe sem edição manual:

```bash
cp .env.example .env      # valores de desenvolvimento local (gitignored)
docker compose up --build
```

> O `docker compose` carrega automaticamente o `.env` do diretório raiz.
> As variáveis obrigatórias do compose (`${VAR:?}`) já vêm preenchidas no
> `.env.example`; os demais valores têm default de dev no próprio compose.

### Endpoints e health checks

| Serviço | Endpoint local | Health check |
|---|---|---|
| Lançamentos (A) | http://localhost:8080 | http://localhost:8080/actuator/health |
| Consolidado (B) | http://localhost:8081 | http://localhost:8081/actuator/health |
| PostgreSQL | `localhost:5432` (schemas `lancamentos` e `consolidado`) | `pg_isready` no container |
| Kafka | `kafka:9092` (rede interna do compose) | `kafka-topics --list` no container |
| Structurizr | http://localhost:8089 | — |

As portas de host de Lançamentos e Consolidado podem ser alteradas via
`LANCAMENTOS_PORT` e `CONSOLIDADO_PORT` no `.env`.

### Smoke test (healthchecks UP)

Prova reproduzível (< 5 min) de que os dois serviços sobem e respondem `UP`:

```bash
cp .env.example .env            # se ainda não existir (gitignored)
docker compose up --build -d    # sobe postgres, kafka, lancamentos e consolidado
bash scripts/smoke-test.sh      # aguarda e valida os dois /actuator/health
```

Saída esperada:

```text
lancamentos: {"status":"UP"}
consolidado: {"status":"UP"}
OK: lancamentos e consolidado UP
```

Equivalente manual (após o compose):

```bash
curl localhost:8080/actuator/health   # {"status":"UP"}
curl localhost:8081/actuator/health   # {"status":"UP"}
```

O script aceita `LANCAMENTOS_URL`, `CONSOLIDADO_URL` e `HEALTH_TIMEOUT_SECONDS`
(default 120s) para apontar para outras portas/hosts. Para encerrar:
`docker compose down`.

## Testes e qualidade

```bash
# Testes unitários + integração + JaCoCo (cada serviço)
mvn -B -f repos/lancamentos verify
mvn -B -f repos/consolidado verify
```

Os testes de integração usam Testcontainers (PostgreSQL) e são pulados quando não há
daemon Docker acessível. O CI executa os mesmos comandos com serviços efêmeros de
PostgreSQL e Kafka (`.github/workflows/quality.yml`).

### CI (GitHub Actions)

| Workflow | Gatilho | O que roda |
|---|---|---|
| `analysis.yml` | PR → `dev` | gitleaks (segredos) + CodeQL (SAST Java) |
| `dependabot.yml` | PR → `dev` | Dependency Review (falha em vulnerabilidade crítica) |
| `quality.yml` | PR → `master`/`dev` | `mvn verify` dos dois serviços (testes + JaCoCo ≥ 80%) com PostgreSQL e Kafka efêmeros |
| `infra.yml` | Push/PR com mudanças em `repos/infra/**` | `terraform fmt -check`, `terraform validate`, Trivy e checkov (estático, sem credencial AWS) |

Além dos workflows, `.github/dependabot.yml` configura as atualizações semanais
de dependências Maven (serviços A e B) e GitHub Actions.

## Roadmap

Itens **não implementados hoje** (planejados em `docs/ROADMAP.md`):

- **Consolidado (leitura):** consumer Kafka do tópico `lancamento.criado`,
  Inbox/idempotência, projeção de saldo, endpoint `GET /consolidado` com meta de
  50 req/s e DLQ.
- **Testes end-to-end:** fluxo completo escrita → Kafka → leitura (o wrapper
  `./mvnw` está incompleto e não há perfil `-Pe2e`).
- **Teste de carga:** cenário k6/JMeter para 50 req/s no Consolidado (não existe
  `load-test/`).
- **Segurança de borda:** API Gateway, AWS WAF, Amazon Cognito (JWT/refresh),
  Secrets Manager e rate limiting — apenas desenhados nas ADRs e no C4.
- **Resiliência:** retry com backoff, circuit breaker, DLQ e idempotência do
  `POST /lancamentos`.
- **Observabilidade avançada:** métricas e tracing distribuído (CloudWatch/X-Ray).
- **Release automatizada:** `semantic-release` configurado em `.releaserc.json`,
  mas ainda não há workflow de release em `.github/workflows/`.
- **DAST:** OWASP ZAP executado contra o ambiente local.
- **Infra real:** `terraform apply`, backend remoto e autenticação OIDC no CI
  (hoje a infra é apenas declarada e validada estaticamente).

## Documentação

- `docs/adrs/` — decisões de arquitetura (MADR)
- `docs/ARCHITECTURE.md` — arquitetura alvo
- `docs/ROADMAP.md` — planejamento por sprint
- `docs/BUSINESS.md`, `docs/GLOSSARY.md`, `docs/TECH_DEBT.md`
- `workspace.dsl` — modelo C4 (Structurizr)
- `repos/infra/README.md` — IaC/FinOps (Terraform declarado)
- `repos/lancamentos/README.md` e `repos/consolidado/README.md` — visão por serviço
