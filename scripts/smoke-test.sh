#!/usr/bin/env bash
# Copyright (C) 2026 MAX JEISON PRASS TECNOLOGIA LTDA (CNPJ 26.360.770/0001-39)
# All rights reserved.
# PROPRIETARY AND CONFIDENTIAL.
# No part of this software may be reproduced, distributed, or transmitted
# in any form or by any means without express written permission.
#
# Smoke test do compose local: prova que Lancamentos (8080) e Consolidado (8081)
# respondem {"status":"UP"} em GET /actuator/health.
#
# Uso (apos `cp .env.example .env && docker compose up --build -d`):
#   bash scripts/smoke-test.sh
#
# Variaveis opcionais: LANCAMENTOS_URL, CONSOLIDADO_URL, HEALTH_TIMEOUT_SECONDS.

set -euo pipefail

LANCAMENTOS_URL="${LANCAMENTOS_URL:-http://localhost:8080}"
CONSOLIDADO_URL="${CONSOLIDADO_URL:-http://localhost:8081}"
HEALTH_TIMEOUT_SECONDS="${HEALTH_TIMEOUT_SECONDS:-120}"

command -v curl >/dev/null 2>&1 || {
  echo "ERRO: curl nao encontrado no PATH" >&2
  exit 1
}

wait_for_up() {
  local name="$1" url="$2" deadline body
  deadline=$(( $(date +%s) + HEALTH_TIMEOUT_SECONDS ))

  while true; do
    body="$(curl -fsS --max-time 2 "${url}/actuator/health" 2>/dev/null || true)"

    if printf '%s' "$body" | grep -Eq '"status"[[:space:]]*:[[:space:]]*"UP"'; then
      printf '%s: %s\n' "$name" "$body"
      return 0
    fi

    if [ "$(date +%s)" -ge "$deadline" ]; then
      printf 'ERRO: %s nao respondeu {"status":"UP"} em %ss (%s/actuator/health)\n' \
        "$name" "$HEALTH_TIMEOUT_SECONDS" "$url" >&2
      printf 'Ultima resposta: %s\n' "${body:-<sem resposta>}" >&2
      return 1
    fi

    sleep 2
  done
}

status=0
wait_for_up "lancamentos" "$LANCAMENTOS_URL" || status=1
wait_for_up "consolidado" "$CONSOLIDADO_URL" || status=1

if [ "$status" -ne 0 ]; then
  exit "$status"
fi

echo "OK: lancamentos e consolidado UP"
