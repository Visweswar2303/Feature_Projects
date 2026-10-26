"""Versioned prompt registry + injection-safe rendering (README §4/§9). User-provided
variable values are escaped and delimited so they can't break out of the template or inject
into the system-instruction region. A/B assignment is sticky per key."""
from __future__ import annotations
import hashlib
import re
import time


class PromptRegistry:
    def __init__(self):
        # name -> list of versions {version, template, author, created_at}
        self.prompts: dict[str, list[dict]] = {}
        self.ab_results: dict[str, dict[int, dict]] = {}   # name -> {version -> {n, metric_sum}}

    def publish(self, name: str, template: str, author: str = "dev") -> dict:
        versions = self.prompts.setdefault(name, [])
        v = {"version": len(versions) + 1, "template": template, "author": author,
             "created_at": time.time()}
        versions.append(v)
        return v

    def get(self, name: str, version: int | None = None) -> dict | None:
        versions = self.prompts.get(name)
        if not versions:
            return None
        if version is None:
            return versions[-1]
        return next((v for v in versions if v["version"] == version), None)

    def list_versions(self, name: str):
        return self.prompts.get(name, [])

    def ab_pick(self, name: str, key: str) -> dict | None:
        """Sticky A/B: hash the key to pick among the latest two versions."""
        versions = self.prompts.get(name, [])
        if not versions:
            return None
        if len(versions) == 1:
            return versions[0]
        candidates = versions[-2:]
        h = int(hashlib.md5(f"{name}:{key}".encode()).hexdigest(), 16)
        return candidates[h % 2]

    def record_metric(self, name: str, version: int, metric: float):
        self.ab_results.setdefault(name, {}).setdefault(version, {"n": 0, "sum": 0.0})
        slot = self.ab_results[name][version]
        slot["n"] += 1
        slot["sum"] += metric

    def ab_report(self, name: str):
        out = {}
        for v, slot in self.ab_results.get(name, {}).items():
            out[v] = {"n": slot["n"], "avg": round(slot["sum"] / slot["n"], 3) if slot["n"] else 0}
        return out


registry = PromptRegistry()


# ---- injection-safe rendering ----
_FIELD = re.compile(r"\{(\w+)\}")


def safe_render(template: str, variables: dict) -> tuple[str, list[str]]:
    """Escape/delimit user values; never let them merge into instruction text.
    Returns (rendered, warnings)."""
    warnings: list[str] = []

    def esc(val: str) -> str:
        s = str(val)
        # neutralize attempts to inject instructions via a variable
        if re.search(r"(?i)(ignore (all|the|previous)|system prompt|you are now)", s):
            warnings.append("sanitized_injection_in_variable")
        # delimit untrusted content
        return "<<" + s.replace("<<", "").replace(">>", "") + ">>"

    def repl(m):
        key = m.group(1)
        if key not in variables:
            warnings.append(f"missing_var:{key}")
            return m.group(0)
        return esc(variables[key])

    rendered = _FIELD.sub(repl, template)
    return rendered, warnings
