---
project: raiz
---

# PRD: Readequação da CLI `.ralph-engine` → `.eklus`

## Introduction

O projeto foi provisionado numa versão defasada da CLI do motor (`.ralph-engine`,
agente "Ralph"). A CLI reestruturou para **`.eklus`** (agente "Eklus", runtime baked
em `/opt/eklus/ia/eklus/`). Este PRD migra os resquícios `.ralph` do workspace para a
convenção `.eklus`, sem tocar em código de negócio — é pré-condição para os PRDs das
fatias do `plano-correcao-eklus.md` rodarem sob a CLI nova.

## Goals

- Eliminar todos os artefatos e referências `ralph-engine`/`ralph`/`.ralph` do
  workspace, alinhando à nomenclatura `eklus`.
- Manter `PERSONAS.md`/`PROJECTS.md` **tracked na raiz** (decisão do cliente — são
  artefatos obrigatórios do onboarding gate, não "ruído").
- Não criar `ia/eklus/` no workspace (o runtime é baked na imagem `/opt/eklus`).

## User Stories

### US-001: Estado operacional `.eklus/state/` migrado

**type:** docs

**required_intelligence:** "flash"

**Description:** Renomear/limpar os arquivos de estado da FSM para os nomes canônicos
do motor Eklus e resetar o header do progress log.

**Acceptance Criteria:**

- [x] Renomear `.eklus/state/.ralph-step` → `.eklus/state/.eklus-step`.
- [x] Renomear `.eklus/state/.last-branch` → `.eklus/state/.eklus-last-branch`.
- [x] Remover `.eklus/state/.ralph-halt` (marcador halt legado).
- [x] `progress.txt` com header `# Eklus Progress Log` (resetado, sem resíduo Ralph).
- [x] Criar `.eklus/state/progress.archive.txt` com header
      `# Eklus Progress Archive — Full granular logs (auto-compressed from progress.txt)`.
- [x] Arquivar/remover `.eklus/state/story-context/` (router-stderr.txt + story.json
      legados do router ralph).

### US-002: Imagens BYOI `.ralph/images` → `.eklus/images`

**type:** docs

**required_intelligence:** "flash"

**project:** consolidado

**Description:** Consolidar a migração das imagens de teste offline BYOI para o
diretório canônico `.eklus/images`, removendo o resíduo `.ralph`.

**Acceptance Criteria:**

- [x] Deletar `repos/consolidado/.ralph/` (residual: `images/Dockerfile.test` +
      `images/recipes.json`).
- [x] Confirmar que `repos/consolidado/.eklus/images/` já contém as cópias
      (`Dockerfile.test` + `recipes.json`).
- [x] Atualizar a referência `.ralph/images/Dockerfile.test` → `.eklus/images/Dockerfile.test`
      em `repos/lancamentos/AGENTS.md` (§Testes — cache offline BYOI).
- [x] Confirmar que `repos/lancamentos/.ralph/` já foi removido (git status `D`).

### US-003: PERSONAS.md e PROJECTS.md alinhados ao motor Eklus

**type:** docs

**required_intelligence:** "flash"

**Description:** Atualizar o registro central de personas para a nomenclatura `eklus`
do agente autônomo e os headers de geração para o onboarding config-driven.

**Acceptance Criteria:**

- [x] `PERSONAS.md` header "Gerado por `ralph-engine-onboarding` (generate-topology.sh)"
      → "Gerado por `eklus-engine-onboarding` (config-driven)".
- [x] `PERSONAS.md` §1 linha `<raiz>/ia/ralph/` → persona `eklus` com log
      `[Contexto: Eklus — Autonomous Coding Agent]`.
- [x] `PERSONAS.md` §3.1 persona `ralph` → `eklus` (repo_path `<raiz>/ia/eklus/`,
      active_skills `eklus`, `prd`).
- [x] `PERSONAS.md` footer "sidecar `ralph-mcp`"/"skill `ralph`" → `eklus-mcp`/`eklus`.
- [x] `PROJECTS.md` header "Gerado por `ralph-engine-onboarding`" → `eklus-engine-onboarding`.
- [x] Ambos permanecem **tracked** na raiz.

### US-004: Referências `ralph-engine` → `eklus-engine` (docs)

**type:** docs

**required_intelligence:** "flash"

**Description:** Corrigir todas as referências textuais ao motor ralph nos AGENTS.md,
docs e scripts.

**Acceptance Criteria:**

- [x] Trocar "(ralph-engine)" → "(eklus-engine)" em: `AGENTS.md` (raiz),
      `repos/lancamentos/AGENTS.md`, `repos/consolidado/AGENTS.md`, `repos/infra/AGENTS.md`.
- [x] `docs/GITFLOW.md`: "motor `ralph-engine`" → "motor `eklus-engine`" e
      "`ralph-engine/docs/...`" → "`eklus-engine/docs/...`" (todas as ocorrências).
- [x] `ia/graphrag/repos.py`: docstring "gerada por ralph-engine-onboarding" →
      "gerada por eklus-engine-onboarding".
- [x] `CHANGELOG.md` seção legada ("Changelog do Cliente"): "framework ralph-engine" →
      "framework eklus-engine" (edição pontual autorizada, apenas da seção manual).

## Functional Requirements

- FR-1: Nenhuma ocorrência de `ralph-engine`, `ralph-mcp`, `ralph.sh`, `ia/ralph`,
  `ralph-engine-onboarding` ou `.ralph/` deve restar em artefatos versionados do workspace.
- FR-2: O runtime `ia/eklus/` permanece fora do workspace (baked em `/opt/eklus`).

## Non-Goals

- Não renomear pacotes `com.verx.cashflow` (escopo do PRD Faxina de credibilidade).
- Não tocar em código de negócio, Terraform, FinOps ou CI.
- Não criar/editar `CHANGELOG.md` além da seção legada manual (o restante é machine-owned).

## Success Metrics

- `grep -rE 'ralph-engine|ralph-mcp|ralph\.sh|ia/ralph|\.ralph/'` (excluindo `.git`
  e histórico do CHANGELOG machine-owned) retorna vazio em artefatos versionados.
- `.eklus/state/` usa os nomes canônicos (`eklus-step`, `eklus-last-branch`,
  `progress.archive.txt`).
