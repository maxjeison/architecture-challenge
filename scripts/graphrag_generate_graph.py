#!/usr/bin/env python3
# Copyright (C) 2026 MAX JEISON PRASS TECNOLOGIA LTDA (CNPJ 26.360.770/0001-39)
# All rights reserved.
# PROPRIETARY AND CONFIDENTIAL.
# No part of this software may be reproduced, distributed, or transmitted
# in any form or by any means without express written permission.

"""Extrator GraphRAG — grafo {nodes, edges} determinístico do repo raiz (solução).

Emite o mapa da solução no schema comum ADR-004: repos declarados (PROJECTS.md),
ADRs (docs/INDICE_ADRS.md), serviços do compose, schemas do init.sql e termos do
glossário — com as relações estruturais entre eles. Determinístico: varredura
ordenada, sem timestamp, saída byte-idêntica.
"""

import argparse
import json
import re
from pathlib import Path

_PATH_RE = re.compile(r"(?m)^\s*-\s*path:\s*(.+)$")
_ADR_RE = re.compile(r"(?m)^\|\s*(\d{4})\s*\|")
_SERVICE_RE = re.compile(r"^  ([A-Za-z0-9_-]+):\s*$")
_DEPENDS_ON_RE = re.compile(r"^    depends_on:\s*$")
_DEPENDENCY_RE = re.compile(r"^      ([A-Za-z0-9_-]+):\s*$")
_SCHEMA_RE = re.compile(r"(?im)\bCREATE\s+SCHEMA\s+(?:IF\s+NOT\s+EXISTS\s+)?([A-Za-z_][\w]*)")
_GLOSSARY_RE = re.compile(r"(?m)^-\s+\*\*(.+?)\*\*\s*(?:—|-)")


def _line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def _repo_name(path):
    p = path.strip().strip('"').strip("'")
    if p == ".":
        return "raiz"
    if p.startswith("repos/"):
        return p.split("/", 1)[1]
    return p


def build(root):
    nodes = []
    edges = []
    seen = set()

    def add_node(nid, ntype, name, rel, line, attrs=None):
        if nid in seen:
            return
        seen.add(nid)
        node = {"id": nid, "type": ntype, "name": name, "file": rel, "line": line}
        if attrs:
            node["attrs"] = attrs
        nodes.append(node)

    # 1. repos (PROJECTS.md)
    repos = []
    projects_md = root / "PROJECTS.md"
    if projects_md.is_file():
        text = projects_md.read_text(encoding="utf-8")
        for m in _PATH_RE.finditer(text):
            name = _repo_name(m.group(1))
            if name in seen:
                continue
            add_node(name, "repo", name, "PROJECTS.md", _line_of(text, m.start()))
            repos.append(name)

    # 2. ADRs (docs/INDICE_ADRS.md)
    indice = root / "docs" / "INDICE_ADRS.md"
    if indice.is_file():
        text = indice.read_text(encoding="utf-8")
        for m in _ADR_RE.finditer(text):
            adr = f"ADR-{m.group(1)}"
            add_node(adr, "adr", adr, "docs/INDICE_ADRS.md", _line_of(text, m.start()))

    # 3. serviços do compose (docker-compose.yml) + depends_on
    compose = root / "docker-compose.yml"
    if compose.is_file():
        lines = compose.read_text(encoding="utf-8").splitlines()
        current = None
        in_depends = False
        in_services = False
        for idx, line in enumerate(lines, start=1):
            if line == "services:":
                in_services = True
                continue
            if line and not line.startswith(" ") and line != "services:":
                in_services = False
                continue
            if not in_services:
                continue
            sm = _SERVICE_RE.match(line)
            if sm:
                current = sm.group(1)
                add_node(current, "service", current, "docker-compose.yml", idx)
                in_depends = False
                continue
            dm = _DEPENDS_ON_RE.match(line)
            if dm:
                in_depends = True
                continue
            dep = _DEPENDENCY_RE.match(line)
            if dep and in_depends and current:
                edges.append({
                    "from": current, "to": dep.group(1), "type": "depends_on",
                    "file": "docker-compose.yml", "line": idx,
                })

    # 4. schemas (postgres/init.sql)
    init_sql = root / "postgres" / "init.sql"
    if init_sql.is_file():
        text = init_sql.read_text(encoding="utf-8")
        for m in _SCHEMA_RE.finditer(text):
            schema = m.group(1)
            nid = f"schema.{schema}"
            add_node(nid, "schema", schema, "postgres/init.sql", _line_of(text, m.start()))

    # 5. glossário (docs/GLOSSARY.md)
    glossary = root / "docs" / "GLOSSARY.md"
    if glossary.is_file():
        text = glossary.read_text(encoding="utf-8")
        for m in _GLOSSARY_RE.finditer(text):
            term = m.group(1).strip()
            if term:
                add_node(term, "domain", term, "docs/GLOSSARY.md", _line_of(text, m.start()))

    # relações estruturais entre repos (nível solução)
    for child in ("lancamentos", "consolidado", "infra"):
        if child in repos:
            edges.append({
                "from": "raiz", "to": child, "type": "contains",
                "file": "PROJECTS.md", "line": 1,
            })
    if "lancamentos" in repos and "consolidado" in repos:
        edges.append({
            "from": "lancamentos", "to": "consolidado", "type": "produces",
            "file": "docs/GLOSSARY.md", "line": 1,
        })

    # repo → schema
    for schema in ("lancamentos", "consolidado"):
        if schema in repos:
            edges.append({
                "from": schema, "to": f"schema.{schema}", "type": "owns_schema",
                "file": "postgres/init.sql", "line": 1,
            })

    # dedupe de arestas preservando ordem, sem self-loop
    deduped = []
    seen_edges = set()
    for e in edges:
        if e["from"] == e["to"]:
            continue
        key = (e["from"], e["to"], e["type"])
        if key in seen_edges:
            continue
        seen_edges.add(key)
        deduped.append(e)

    return {"nodes": nodes, "edges": deduped}


def main():
    parser = argparse.ArgumentParser(description="Extrator GraphRAG do repo raiz")
    parser.add_argument("--out", default="scripts/out/graph.json")
    args = parser.parse_args()
    graph = build(Path.cwd())
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
