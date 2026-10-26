"""Evaluation harness for the Research & Report Agent (research-grade).

Metrics:
  - coverage        : every outline section produced a draft
  - citation_integrity : every section is EITHER cited (>=1 source) OR explicitly
    flagged '[UNVERIFIED...]' — i.e. no silently-unsourced claims
  - avg_sources     : mean sources gathered per section
  - report_assembled: a non-empty report with a Sources section was produced

Run:  python -m app.eval   [--json]
NETWORK/MOCK caveat: web_search/web_fetch are REAL. Offline / no network,
sections are produced but flagged [UNVERIFIED]; citation_integrity still holds
(flagging counts as integrity). With a key + network, sections carry real [S#]
citations to fetched URLs.
"""
from __future__ import annotations

import argparse
import json

from .agent import run_research

TOPICS = [
    "benefits of unit testing",
    "overview of vector databases",
]


def evaluate(max_steps: int = 6) -> dict:
    per = []
    for topic in TOPICS:
        tr = run_research(topic, max_sections=2, sources_per_section=2, max_steps=max_steps)
        integrity = all(s["supported"] or "[UNVERIFIED" in s["draft"] for s in tr.sections)
        per.append({
            "topic": topic,
            "sections": len(tr.sections),
            "coverage": len(tr.sections) == len(tr.outline) and len(tr.outline) > 0,
            "citation_integrity": integrity,
            "sources": len(tr.sources),
            "network_ok": tr.network_ok,
            "report_assembled": tr.report.strip().startswith("#") and "## Sources" in tr.report,
        })
    n = len(per)
    return {
        "n_topics": n,
        "llm_mode": "real" if any(not p["network_ok"] is None for p in per) else "mock",
        "coverage": round(sum(p["coverage"] for p in per) / n, 3),
        "citation_integrity": round(sum(p["citation_integrity"] for p in per) / n, 3),
        "avg_sources": round(sum(p["sources"] for p in per) / n, 2),
        "report_assembled": round(sum(p["report_assembled"] for p in per) / n, 3),
        "network_ok": all(p["network_ok"] for p in per),
        "per_topic": per,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-steps", type=int, default=6)
    args = ap.parse_args()
    rep = evaluate(max_steps=args.max_steps)
    if args.json:
        print(json.dumps(rep, indent=2)); return
    print("Research & Report eval")
    print(f"  coverage           : {rep['coverage']}")
    print(f"  citation_integrity : {rep['citation_integrity']}")
    print(f"  avg_sources        : {rep['avg_sources']}")
    print(f"  report_assembled   : {rep['report_assembled']}")
    print(f"  network_ok         : {rep['network_ok']}")
    print("  note: web tools are REAL; offline, sections are flagged [UNVERIFIED] (integrity preserved). "
          "Set OPENAI_API_KEY + network for cited reports.")


if __name__ == "__main__":
    main()
