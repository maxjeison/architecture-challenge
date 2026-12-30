#!/usr/bin/env python3
# Copyright (C) 2026 MAX JEISON PRASS TECNOLOGIA LTDA (CNPJ 26.360.770/0001-39)
# All rights reserved.
# PROPRIETARY AND CONFIDENTIAL.
# No part of this software may be reproduced, distributed, or transmitted
# in any form or by any means without express written permission.

"""Extrator GraphRAG — grafo {nodes, edges} determinístico do repo (Java/Spring Boot).

Emite os símbolos reais do repo no schema comum ADR-004: tipos Java (classes,
interfaces, enums, records), tabelas das migrações Flyway e tópicos Kafka.
Determinístico: varredura ordenada por path, sem timestamp, saída byte-idêntica.
"""

import argparse
import json
import os
import re
import tempfile
from pathlib import Path

_TYPE_RE = re.compile(
    r"(?m)^(?:(?:public|protected|private)[ \t]+)?"
    r"(?:(?:abstract|static|final|sealed|non-sealed)[ \t]+)*"
    r"(class|interface|enum|record)[ \t]+([A-Z][A-Za-z0-9_]*)"
)
_PACKAGE_RE = re.compile(r"(?m)^[ \t]*package[ \t]+([\w.]+)[ \t]*;")
_IMPORT_RE = re.compile(r"(?m)^[ \t]*import[ \t]+[\w.*]+[ \t]*;")
_CREATE_TABLE_RE = re.compile(r"(?im)\bCREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([A-Za-z_][\w]*)")
_TOPIC_RE = re.compile(r'"([a-z][a-z0-9_]*\.[a-z0-9_.\-]+)"')
_KAFKA_LISTENER_RE = re.compile(r"@KafkaListener")
_APP_NAME_RE = re.compile(r"(?m)^[ \t]*name:[ \t]*([\w\-]+)")
_SQL_REF_RE = re.compile(r"(?i)\b(INSERT\s+INTO|INTO|UPDATE|FROM|JOIN)\s+([A-Za-z_][\w]*)")

_KIND_ANNOTATIONS = (
    ("@SpringBootApplication", "application"),
    ("@RestController", "controller"),
    ("@Controller", "controller"),
    ("@Service", "service"),
    ("@Repository", "repository"),
    ("@Component", "component"),
    ("@Configuration", "config"),
    ("@Entity", "entity"),
    ("@Table(", "entity"),
)


def _line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def _camel_to_snake(name):
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    return s.lower()


def _kind(decl, text):
    for annotation, kind in _KIND_ANNOTATIONS:
        if annotation in text:
            return kind
    if decl == "record":
        return "record"
    if decl == "enum":
        return "enum"
    if decl == "interface":
        return "interface"
    return "class"


def _mask_imports_package(text):
    def _blank(m):
        return re.sub(r"[^\n]", " ", m.group(0))

    text = _IMPORT_RE.sub(_blank, text)
    return _PACKAGE_RE.sub(_blank, text)


def _app_name(root):
    for candidate in ("src/main/resources/application.yml", "src/main/resources/application.yaml"):
        p = root / candidate
        if p.is_file():
            m = _APP_NAME_RE.search(p.read_text(encoding="utf-8"))
            if m:
                return m.group(1)
    return root.name


def build(root):
    nodes = []
    edges = []
    seen = set()
    type_by_fqn = {}
    simple_to_fqn = {}
    file_texts = {}

    java_root = root / "src" / "main" / "java"
    for fp in sorted(java_root.rglob("*.java")):
        rel = fp.relative_to(root).as_posix()
        if fp.name == "package-info.java":
            continue
        text = fp.read_text(encoding="utf-8")
        file_texts[rel] = text
        pm = _PACKAGE_RE.search(text)
        pkg = pm.group(1) if pm else ""
        for m in _TYPE_RE.finditer(text):
            decl, simple = m.group(1), m.group(2)
            fqn = f"{pkg}.{simple}" if pkg else simple
            if fqn in seen:
                continue
            seen.add(fqn)
            node = {
                "id": fqn,
                "type": _kind(decl, text),
                "name": simple,
                "file": rel,
                "line": _line_of(text, m.start()),
            }
            nodes.append(node)
            type_by_fqn[fqn] = node
            simple_to_fqn.setdefault(simple, []).append(fqn)

    fqns = [n["id"] for n in nodes]

    # depends_on (referências entre tipos, preservando posições de linha)
    for fqn in fqns:
        node = type_by_fqn[fqn]
        rel = node["file"]
        masked = _mask_imports_package(file_texts[rel])
        for other in fqns:
            if other == fqn:
                continue
            other_simple = type_by_fqn[other]["name"]
            if len(simple_to_fqn.get(other_simple, [])) != 1:
                continue
            match = re.search(rf"\b{re.escape(other_simple)}\b", masked)
            if match:
                edges.append({
                    "from": fqn,
                    "to": other,
                    "type": "depends_on",
                    "file": rel,
                    "line": _line_of(masked, match.start()),
                })

    # tabelas das migrações Flyway
    db_name = _app_name(root)
    tables = {}
    res_root = root / "src" / "main" / "resources"
    for fp in sorted(res_root.rglob("*.sql")):
        rel = fp.relative_to(root).as_posix()
        text = fp.read_text(encoding="utf-8")
        for m in _CREATE_TABLE_RE.finditer(text):
            tname = m.group(1)
            if tname in tables:
                continue
            tables[tname] = tname
            nodes.append({
                "id": tname,
                "type": "table",
                "name": tname,
                "file": rel,
                "line": _line_of(text, m.start()),
                "attrs": {"database": db_name},
            })

    # entity/record → tabela (maps_to) e tipo → tabela via SQL (reads/writes)
    for fqn in fqns:
        node = type_by_fqn[fqn]
        rel = node["file"]
        text = file_texts.get(rel, "")
        snake = _camel_to_snake(node["name"])
        if snake in tables and node["type"] in ("entity", "record"):
            edges.append({
                "from": fqn, "to": tables[snake], "type": "maps_to",
                "file": rel, "line": node["line"],
            })
        for m in _SQL_REF_RE.finditer(text):
            t = m.group(2).lower()
            if t not in tables:
                continue
            kw = m.group(1).upper()
            etype = "reads" if kw in ("FROM", "JOIN") else "writes"
            edges.append({
                "from": fqn, "to": tables[t], "type": etype,
                "file": rel, "line": _line_of(text, m.start()),
            })

    # tópicos Kafka (constantes/literais no código)
    for fqn in fqns:
        node = type_by_fqn[fqn]
        rel = node["file"]
        text = file_texts.get(rel, "")
        for m in _TOPIC_RE.finditer(text):
            topic = m.group(1)
            if not any(nd["id"] == topic and nd["type"] == "topic" for nd in nodes):
                nodes.append({
                    "id": topic, "type": "topic", "name": topic,
                    "file": rel, "line": _line_of(text, m.start()),
                })
            edges.append({
                "from": fqn, "to": topic,
                "type": "consumes" if _KAFKA_LISTENER_RE.search(text) else "produces",
                "file": rel, "line": _line_of(text, m.start()),
            })

    # tópicos de contratos de evento (lado consumidor)
    contracts_root = root / "src" / "test" / "resources" / "contracts"
    if contracts_root.is_dir():
        for fp in sorted(contracts_root.glob("*.json")):
            rel = fp.relative_to(root).as_posix()
            try:
                data = json.loads(fp.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            event_type = data.get("eventType")
            if not isinstance(event_type, str):
                continue
            if not any(nd["id"] == event_type and nd["type"] == "topic" for nd in nodes):
                nodes.append({
                    "id": event_type, "type": "topic", "name": event_type,
                    "file": rel, "line": 1,
                })
            app = next((nd["id"] for nd in nodes if nd["type"] == "application"), None)
            if app:
                edges.append({
                    "from": app, "to": event_type, "type": "consumes",
                    "file": rel, "line": 1,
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
    parser = argparse.ArgumentParser(description="Extrator GraphRAG do repo Java")
    parser.add_argument("--out", default="scripts/out/graph.json")
    args = parser.parse_args()
    graph = build(Path.cwd())
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(graph, ensure_ascii=False, indent=2) + "\n"
    # Escrita atômica (temp no mesmo diretório + os.replace): o regen do loop
    # roda como `eklus` e o graph.json pré-existente pode ser owned por outro
    # usuário (ex.: `node` no host); o rename exige apenas write no diretório
    # (group-writable 2775), nunca write no inode do arquivo destino.
    fd, tmp_path = tempfile.mkstemp(dir=out.parent, prefix=".graph.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(payload)
        os.chmod(tmp_path, 0o664)
        os.replace(tmp_path, out)
    except BaseException:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


if __name__ == "__main__":
    main()
