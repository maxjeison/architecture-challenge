#!/usr/bin/env python3
# Copyright (C) 2026 MAX JEISON PRASS TECNOLOGIA LTDA (CNPJ 26.360.770/0001-39)
# All rights reserved.
# PROPRIETARY AND CONFIDENTIAL.
# No part of this software may be reproduced, distributed, or transmitted
# in any form or by any means without express written permission.

"""Extrator GraphRAG — grafo {nodes, edges} determinístico do repo infra (Terraform).

Emite blocos HCL (resource/data/module/variable/output), lambdas e as referências
entre eles (module.*, var.*, aws_*.*, lambda/<name>) no schema comum ADR-004.
Determinístico: varredura ordenada por path, sem timestamp, saída byte-idêntica.
"""

import argparse
import json
import re
from pathlib import Path

_RESOURCE_RE = re.compile(r'(?m)^\s*(resource|data)\s+"([^"]+)"\s+"([^"]+)"')
_MODULE_RE = re.compile(r'(?m)^\s*module\s+"([^"]+)"')
_VARIABLE_RE = re.compile(r'(?m)^\s*variable\s+"([^"]+)"')
_OUTPUT_RE = re.compile(r'(?m)^\s*output\s+"([^"]+)"')
_MODULE_VAR_REF_RE = re.compile(r"\b(?:module|var)\.([A-Za-z0-9_]+)")
_RESOURCE_REF_RE = re.compile(r"\b(aws_[a-z0-9_]+)\.([A-Za-z0-9_]+)")
_LAMBDA_REF_RE = re.compile(r"lambda/([A-Za-z0-9_]+)")


def _line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def build(root):
    nodes = []
    edges = []
    seen = set()
    # (rel_file, line, node_id) — blocos por arquivo, em ordem de emissão
    file_blocks = {}

    def add_node(nid, ntype, name, rel, line):
        if nid in seen:
            return
        seen.add(nid)
        nodes.append({
            "id": nid, "type": ntype, "name": name,
            "file": rel, "line": line,
        })
        file_blocks.setdefault(rel, []).append((line, nid))

    # lambdas (funções Python) primeiro — são alvo de referências das .tf
    for fp in sorted(root.rglob("lambda/*/index.py")):
        rel = fp.relative_to(root).as_posix()
        name = fp.parent.name
        add_node(name, "lambda", name, rel, 1)

    for fp in sorted(root.rglob("*.tf")):
        rel = fp.relative_to(root).as_posix()
        text = fp.read_text(encoding="utf-8")
        for m in _RESOURCE_RE.finditer(text):
            kind, typ, name = m.group(1), m.group(2), m.group(3)
            nid = f"{typ}.{name}"
            add_node(nid, kind, nid, rel, _line_of(text, m.start()))
        for m in _MODULE_RE.finditer(text):
            name = m.group(1)
            add_node(name, "module", name, rel, _line_of(text, m.start()))
        for m in _VARIABLE_RE.finditer(text):
            name = m.group(1)
            add_node(name, "variable", name, rel, _line_of(text, m.start()))
        for m in _OUTPUT_RE.finditer(text):
            name = m.group(1)
            add_node(name, "output", name, rel, _line_of(text, m.start()))

    # referências: cada referência pertence ao bloco mais próximo acima dela
    node_ids = {n["id"] for n in nodes}
    for fp in sorted(root.rglob("*.tf")):
        rel = fp.relative_to(root).as_posix()
        text = fp.read_text(encoding="utf-8")
        blocks = sorted(file_blocks.get(rel, []))  # (line, nid)
        if not blocks:
            continue

        def owner(line):
            cur = None
            for bl, nid in blocks:
                if bl <= line:
                    cur = nid
                else:
                    break
            return cur

        refs = []
        for m in _MODULE_VAR_REF_RE.finditer(text):
            refs.append((_line_of(text, m.start()), m.group(1)))
        for m in _RESOURCE_REF_RE.finditer(text):
            refs.append((_line_of(text, m.start()), f"{m.group(1)}.{m.group(2)}"))
        for m in _LAMBDA_REF_RE.finditer(text):
            refs.append((_line_of(text, m.start()), m.group(1)))

        for line, target in refs:
            src = owner(line)
            if src is None or target == src or target not in node_ids:
                continue
            edges.append({
                "from": src, "to": target, "type": "depends_on",
                "file": rel, "line": line,
            })

    deduped = []
    seen_edges = set()
    for e in edges:
        key = (e["from"], e["to"], e["type"])
        if key in seen_edges:
            continue
        seen_edges.add(key)
        deduped.append(e)

    return {"nodes": nodes, "edges": deduped}


def main():
    parser = argparse.ArgumentParser(description="Extrator GraphRAG do repo infra")
    parser.add_argument("--out", default="scripts/out/graph.json")
    args = parser.parse_args()
    graph = build(Path.cwd())
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
