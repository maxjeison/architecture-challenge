---
project: lancamentos
---

# PRD: Fatia 1 — Lançamentos sobe e é testado subindo

## Introduction

Resolve o apontamento da Verx sobre "problemas na configuração de inicialização, sem
testes que validassem". Completa o `application.yml` e adiciona um teste de contexto
que prova a subida completa (incluindo Flyway) com Testcontainers.

## Goals

- Configuração de inicialização de lançamentos completa e 12-Factor.
- Prova automatizada de que o serviço sobe (contexto + Flyway + health).

## User Stories

### US-001: `application.yml` completo (datasource/Kafka/Flyway/JDBC)

**type:** feature

**required_intelligence:** "flash"

**Description:** Completar a configuração de boot com valores por variável de
ambiente e defaults de desenvolvimento.

**Acceptance Criteria:**

- [x] `repos/lancamentos/src/main/resources/application.yml` configura datasource
      (url/user/pass via env), Kafka (bootstrap-servers + producer), Flyway e JDBC.
- [x] Valores via variáveis de ambiente com defaults de desenvolvimento — sem
      credencial hardcoded (ADR-0007).
- [x] `spring.flyway.enabled=true`; migrações aplicam no boot.

### US-002: Teste de contexto com Testcontainers (PostgreSQL + Kafka)

**type:** feature

**required_intelligence:** "pro"

**Description:** Teste `@SpringBootTest` que prova a inicialização completa do serviço,
incluindo a migração Flyway.

**Acceptance Criteria:**

- [x] `@SpringBootTest` com Testcontainers PostgreSQL + Kafka prova o boot completo
      (contexto + Flyway migra o schema `lancamentos`).
- [x] Teste falha se o contexto não sobe (asserção sobre o `ApplicationContext`/Flyway).
- [x] `mvn -B -f repos/lancamentos verify` verde, incluindo o teste de subida.

### US-003: Smoke test do compose (healthchecks UP)

**type:** feature

**required_intelligence:** "flash"

**Description:** Provar, após o compose, que os dois serviços respondem `UP`.

**Acceptance Criteria:**

- [x] Após `docker compose up --build`, `curl localhost:8080/actuator/health` e
      `curl localhost:8081/actuator/health` retornam `{"status":"UP"}`.
- [x] Comando de prova documentado no README (reproduzível em < 5 min).

## Functional Requirements

- FR-1: Lançamentos sobe a partir de configuração 12-Factor (sem hardcode).
- FR-2: A subida é validada por teste automatizado (não só manual).

## Non-Goals

- Nenhuma mudança de schema/contrato nesta fatia.
- Não implementar o Consolidado (Fatia 2).

## Success Metrics

- `mvn -B -f repos/lancamentos verify` verde com o teste de contexto.
- Health `UP` em `8080` e `8081` após o compose.
