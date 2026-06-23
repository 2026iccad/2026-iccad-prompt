#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Minimal offline demo for an anonymized HT-GraphRAG-style artifact.

This script is intentionally self-contained and does not require Neo4j or an LLM API.
It demonstrates the smallest reproducible path reviewers usually need to inspect:

1. read a resolved suspicious-node file, standing in for Stage-I output;
2. retrieve bounded forward/backward subgraphs from a local DFG JSON;
3. compress sibling bit-level nodes conservatively;
4. emit a deterministic verifier report with semantic and structural channels.

The full pipeline can replace this local graph reader with `query_subgraphs.py`, which
queries Neo4j and uses the same forward/backward subgraph idea.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class ParsedName:
    raw: str
    canonical: str
    base: str
    bit: Optional[int]


def parse_signal_name(name: str) -> ParsedName:
    raw = str(name or "")
    m = re.match(r"^(.*)\[(\d+)\]$", raw)
    if m:
        base = m.group(1)
        bit = int(m.group(2))
        return ParsedName(raw=raw, canonical=f"{base}[{bit}]", base=base, bit=bit)
    m = re.match(r"^(.*)_(\d+)_$", raw)
    if m:
        base = m.group(1)
        bit = int(m.group(2))
        return ParsedName(raw=raw, canonical=f"{base}[{bit}]", base=base, bit=bit)
    return ParsedName(raw=raw, canonical=raw, base=raw, bit=None)


def make_bus_label(base: str, bits: Sequence[Optional[int]], raw_names: Sequence[str]) -> str:
    ints = sorted(bit for bit in bits if bit is not None)
    if ints and len(ints) == len(bits):
        if len(ints) == 1:
            return f"{base}[{ints[0]}]"
        if ints == list(range(ints[0], ints[-1] + 1)):
            return f"{base}[{ints[-1]}:{ints[0]}]"
        return f"{base}[{','.join(str(x) for x in ints)}]"
    return raw_names[0] if len(raw_names) == 1 else base


def build_adj(edges: Sequence[Dict[str, Any]]) -> Tuple[Dict[str, List[Dict[str, Any]]], Dict[str, List[Dict[str, Any]]]]:
    out_adj: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    in_adj: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for e in edges:
        out_adj[e["src"]].append(e)
        in_adj[e["dst"]].append(e)
    return out_adj, in_adj


def bounded_reachable_graph(graph: Dict[str, Any], start: str, depth: int, direction: str) -> Dict[str, List[Dict[str, Any]]]:
    node_map = {n["name"]: n for n in graph.get("nodes", [])}
    edges = graph.get("edges", [])
    out_adj, in_adj = build_adj(edges)
    if start not in node_map:
        return {"nodes": [], "edges": []}

    seen = {start}
    q = deque([(start, 0)])
    while q:
        cur, hop = q.popleft()
        if hop >= depth:
            continue
        iter_edges = out_adj.get(cur, []) if direction == "forward" else in_adj.get(cur, [])
        for e in iter_edges:
            nxt = e["dst"] if direction == "forward" else e["src"]
            if nxt not in seen:
                seen.add(nxt)
                q.append((nxt, hop + 1))

    induced_edges = [e for e in edges if e["src"] in seen and e["dst"] in seen]
    return {
        "nodes": [node_map[name] for name in sorted(seen)],
        "edges": sorted(induced_edges, key=lambda e: (e["src"], e["dst"], e.get("edgeType", ""))),
    }


def compute_hops(start: str, graph: Dict[str, List[Dict[str, Any]]], direction: str) -> Dict[str, Optional[int]]:
    names = {n["name"] for n in graph.get("nodes", [])}
    hops: Dict[str, Optional[int]] = {name: None for name in names}
    if start not in names:
        return hops
    out_adj, in_adj = build_adj(graph.get("edges", []))
    q = deque([start])
    hops[start] = 0
    while q:
        cur = q.popleft()
        iter_edges = out_adj.get(cur, []) if direction == "forward" else in_adj.get(cur, [])
        for e in iter_edges:
            nxt = e["dst"] if direction == "forward" else e["src"]
            if nxt in hops and hops[nxt] is None:
                hops[nxt] = (hops[cur] or 0) + 1
                q.append(nxt)
    return hops


def node_signature(name: str, node_map: Dict[str, Dict[str, Any]], edges: Sequence[Dict[str, Any]], hops: Dict[str, Optional[int]]) -> Tuple[Any, ...]:
    sig = []
    my_hop = hops.get(name)
    for e in edges:
        if e["src"] == name:
            neigh = e["dst"]
            direction = "out"
        elif e["dst"] == name:
            neigh = e["src"]
            direction = "in"
        else:
            continue
        parsed = parse_signal_name(neigh)
        neigh_hop = hops.get(neigh)
        hop_delta = None if my_hop is None or neigh_hop is None else neigh_hop - my_hop
        sig.append((direction, e.get("edgeType", e.get("type", "")), parsed.base, hop_delta, node_map.get(neigh, {}).get("nodeType", "")))
    return tuple(sorted(sig))


def compress_graph(start: str, graph: Dict[str, List[Dict[str, Any]]], direction: str) -> Dict[str, Any]:
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    node_map = {n["name"]: n for n in nodes}
    hops = compute_hops(start, graph, direction)

    groups: Dict[Tuple[Any, ...], List[str]] = defaultdict(list)
    for n in nodes:
        p = parse_signal_name(n["name"])
        key = (p.base, hops.get(n["name"]), n.get("nodeType"), n.get("bitWidth"), node_signature(n["name"], node_map, edges, hops))
        groups[key].append(n["name"])

    node_to_group: Dict[str, str] = {}
    compressed_nodes: List[Dict[str, Any]] = []
    merged_groups: List[Dict[str, Any]] = []
    for members in groups.values():
        members = sorted(members, key=lambda x: (parse_signal_name(x).base, parse_signal_name(x).bit is None, parse_signal_name(x).bit or -1, x))
        first = node_map[members[0]]
        parsed = [parse_signal_name(m) for m in members]
        label = make_bus_label(parsed[0].base, [p.bit for p in parsed], [p.canonical for p in parsed])
        for m in members:
            node_to_group[m] = label
        cn = {
            "name": label,
            "nodeType": first.get("nodeType"),
            "bitWidth": first.get("bitWidth"),
            "hop": hops.get(members[0]),
            "members": members,
            "member_count": len(members),
        }
        compressed_nodes.append(cn)
        if len(members) > 1:
            merged_groups.append({"name": label, "member_count": len(members), "members": members, "hop": cn["hop"]})

    edge_map: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
    dropped_internal_edges = 0
    for e in edges:
        s = node_to_group[e["src"]]
        d = node_to_group[e["dst"]]
        if s == d:
            dropped_internal_edges += 1
            continue
        k = (s, d, e.get("edgeType", e.get("type", "")))
        edge_map.setdefault(k, {"src": s, "dst": d, "edgeType": e.get("edgeType", e.get("type")), "raw_edge_count": 0})
        edge_map[k]["raw_edge_count"] += 1

    compressed_nodes.sort(key=lambda n: (n["hop"] is None, n["hop"] if n["hop"] is not None else 9999, n["name"]))
    compressed_edges = sorted(edge_map.values(), key=lambda e: (e["src"], e["dst"], e.get("edgeType", "")))
    return {
        "nodes": compressed_nodes,
        "edges": compressed_edges,
        "merged_groups": sorted(merged_groups, key=lambda g: (-g["member_count"], g["name"])),
        "metrics": {
            "nodes_before": len(nodes),
            "nodes_after": len(compressed_nodes),
            "edges_before": len(edges),
            "edges_after": len(compressed_edges),
            "merged_group_count": len(merged_groups),
            "dropped_internal_edges": dropped_internal_edges,
        },
    }


def best_candidate(item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    candidates = item.get("candidates") or []
    return max(candidates, key=lambda c: c.get("score", 0.0)) if candidates else None


def label_level(score: float) -> str:
    if score >= 0.75:
        return "high"
    if score >= 0.45:
        return "medium"
    return "low"


def structural_level(fg: Dict[str, Any], bg: Dict[str, Any]) -> str:
    edge_count = len(fg.get("edges", [])) + len(bg.get("edges", []))
    merged = len(fg.get("merged_groups", [])) + len(bg.get("merged_groups", []))
    if edge_count >= 6 and merged >= 1:
        return "high"
    if edge_count >= 3:
        return "medium"
    return "low"


def run(args: argparse.Namespace) -> None:
    graph = json.loads(Path(args.graph).read_text(encoding="utf-8"))
    resolved = json.loads(Path(args.resolved).read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    all_subgraphs: List[Dict[str, Any]] = []
    verifier: List[Dict[str, Any]] = []
    design = resolved.get("design", graph.get("design", "sample_design"))

    for item in resolved.get("nodes", []):
        cand = best_candidate(item)
        if not cand:
            continue
        start = cand["name"]
        raw_f = bounded_reachable_graph(graph, start, args.forward_depth, "forward")
        raw_b = bounded_reachable_graph(graph, start, args.backward_depth, "backward")
        fg = compress_graph(start, raw_f, "forward")
        bg = compress_graph(start, raw_b, "backward")
        subgraph_record = {
            "design": design,
            "start_node": {
                "original": item.get("original"),
                "resolved": start,
                "reason": item.get("reason", "sample resolved node"),
                "score": cand.get("score", 0.0),
                "nodeType": cand.get("nodeType"),
                "bitWidth": cand.get("bitWidth"),
            },
            "subgraph": {"forward_subgraph": fg, "backward_subgraph": bg},
        }
        all_subgraphs.append(subgraph_record)
        sem = label_level(float(cand.get("score", 0.0)))
        stru = structural_level(fg, bg)
        suspicious = sem in {"medium", "high"} and stru in {"medium", "high"}
        verifier.append({
            "node": start,
            "semantic_suspicion": sem,
            "structural_support": stru,
            "role": "candidate_trojan_anchor" if suspicious else "benign_or_insufficient_evidence",
            "suspicious": suspicious,
            "evidence_summary": {
                "semantic_prior_score": cand.get("score", 0.0),
                "forward_nodes": len(fg.get("nodes", [])),
                "forward_edges": len(fg.get("edges", [])),
                "backward_nodes": len(bg.get("nodes", [])),
                "backward_edges": len(bg.get("edges", [])),
                "merged_groups": len(fg.get("merged_groups", [])) + len(bg.get("merged_groups", [])),
            },
        })

    (out_dir / "subgraphs.json").write_text(json.dumps(all_subgraphs, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "verifier_report.json").write_text(json.dumps(verifier, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] wrote {out_dir / 'subgraphs.json'}")
    print(f"[OK] wrote {out_dir / 'verifier_report.json'}")
    if verifier:
        hit = sum(1 for x in verifier if x["suspicious"])
        print(f"[SUMMARY] suspicious={hit}/{len(verifier)}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the minimal offline HT-GraphRAG-style demo.")
    ap.add_argument("--graph", default="data_sample/sample_graph.json")
    ap.add_argument("--resolved", default="data_sample/resolved_nodes.json")
    ap.add_argument("--out-dir", default="results_sample")
    ap.add_argument("--forward-depth", type=int, default=3)
    ap.add_argument("--backward-depth", type=int, default=3)
    run(ap.parse_args())


if __name__ == "__main__":
    main()
