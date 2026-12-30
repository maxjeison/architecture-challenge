---
project: raiz
---

# PRD: Fatia 0 — Faxina de credibilidade

## Introduction

Resolve o desalinhamento documentação × implementação, as instruções de execução e o
resquício da Verx, antes de qualquer fatia funcional. É a porta de entrada para o
avaliador: clone limpo + dois comandos sobem o ambiente.

## Goals

- Eliminar o nome `Verx` e o package `com.verx.cashflow` do repositório.
- Reescrever o README para prometer **só o que existe**, com Roadmap honesto.
- Garantir que o boot de dev funcione sem edição manual.
- Arquivar ruído de processo sem quebrar o onboarding gate (PERSONAS/PROJECTS ficam).

## User Stories

### US-001: Renomear package `com.verx.cashflow` → `com.maxjeison.cashflow`

**type:** feature

**required_intelligence:** "flash"

**project:** lancamentos

**Description:** Remover o package e referências textuais à Verx nos dois serviços,
mantendo os testes verdes.

**Acceptance Criteria:**

- [x] Renomear `com.verx.cashflow` → `com.maxjeison.cashflow` em `repos/lancamentos`
      e `repos/consolidado` (estrutura de diretórios + imports + referências no
      `pom.xml`, se aplicável).
- [x] Atualizar `com.verx.cashflow` nos AGENTS.md (`repos/lancamentos/AGENTS.md` §Contrato
      CDC, `repos/consolidado/AGENTS.md` §Contrato CDC).
- [x] Remover referências textuais à "Verx" no repositório (exceto histórico do
      CHANGELOG machine-owned e licença).
- [x] `mvn -B -f repos/lancamentos verify` e `mvn -B -f repos/consolidado verify`
      verdes após o rename (incluindo testes de contrato CDC).

### US-002: README honesto + `.env.example` validado

**type:** docs

**required_intelligence:** "flash"

**Description:** README promete só o que existe hoje; o restante vira seção Roadmap.
`.env.example` deve subir o ambiente sem edição.

**Acceptance Criteria:**

- [x] README reescrito: descreve apenas o que está implementado; o não-implementado
      vira seção "Roadmap" explicitamente marcada.
- [x] `cp .env.example .env && docker compose up --build` sobe o ambiente sem edição
      manual (variáveis `${VAR:?}` resolvidas com defaults de dev).
- [x] Health checks documentados (`8080` lançamentos, `8081` consolidado).

### US-003: Arquivar ruído de processo

**type:** docs

**required_intelligence:** "flash"

**Description:** Mover PRDs antigos/ruído para fora do caminho do avaliador,
preservando os artefatos obrigatórios do motor na raiz.

**Acceptance Criteria:**

- [x] Arquivar PRDs antigos de `docs/prd/*` e `repos/*/docs/prd/*` para `docs/processo/`
      (ou pasta de arquivo equivalente), sem apagar.
- [x] `PERSONAS.md`, `PROJECTS.md` e `AGENTS.md` permanecem na raiz (tracked).
- [x] Não criar ADR novo, não tocar em Terraform/FinOps, não documentar o que não
      foi implementado.

## Functional Requirements

- FR-1: Repositório não deve conter o package `com.verx.cashflow` nem o nome "Verx"
  (fora de histórico machine-owned).
- FR-2: Boot de dev reproduzível em clone limpo com exatamente dois comandos.

## Non-Goals

- Nenhuma mudança de arquitetura, schema ou contrato nesta fatia.
- Não reescrever o CHANGELOG (machine-owned).

## Success Metrics

- `grep -r "com.verx.cashflow"` (fora do `.git`) retorna vazio.
- `cp .env.example .env && docker compose up --build` conclui e expõe health UP.
