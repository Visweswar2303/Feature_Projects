"""Evaluation harness for the Observability & Tracing Layer.

Checks the trace is well-formed: one root, every non-root span has a valid
parent, timing present (end >= start), tokens recorded, tree reconstructs all
spans. Run: python -m app.eval [--json]
"""
from __future__ import annotations

import argparse
import json

from .agent import traced_run


def _count_tree(node) -> int:
    return 1 + sum(_count_tree(c) for c in node["children"])


def evaluate() -> dict:
    answer, tr = traced_run("What is 24*7+100?")
    ids = {s.span_id for s in tr.spans}
    valid_parents = all((s.parent_id is None) or (s.parent_id in ids) for s in tr.spans)
    timing_ok = all(s.end_ms >= s.start_ms for s in tr.spans)
    roots = [s for s in tr.spans if s.parent_id is None]
    tree = tr.tree()
    tree_count = sum(_count_tree(r) for r in tree["roots"])
    tokens_recorded = any("prompt_tokens" in s.attributes for s in tr.spans)
    from .agent import _llm
    return {
        "llm_mode": _llm.mode,
        "n_spans": len(tr.spans),
        "single_root": len(roots) == 1,
        "valid_parent_links": valid_parents,
        "timing_present": timing_ok,
        "tokens_recorded": tokens_recorded,
        "tree_reconstructs_all": tree_count == len(tr.spans),
        "well_formed": valid_parents and timing_ok and len(roots) == 1 and tree_count == len(tr.spans),
    }


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--json", action="store_true")
    args = ap.parse_args(); rep = evaluate()
    if args.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Tracing eval  (mode={rep['llm_mode']}, spans={rep['n_spans']})")
    for k, v in rep.items():
        if k not in ("llm_mode", "n_spans"):
            print(f"  {k:24s}: {v}")


if __name__ == "__main__":
    main()
