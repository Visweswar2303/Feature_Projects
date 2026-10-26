"""FastAPI prompt-ops: publish/list versions, injection-safe render, A/B assignment +
metric recording + report. Guardrail: variable escaping/delimiting (README §9)."""
from __future__ import annotations
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .registry import registry, safe_render

app = FastAPI(title="Prompt Management and Versioning", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class PublishRequest(BaseModel):
    name: str
    template: str
    author: str = "dev"


class RenderRequest(BaseModel):
    name: str
    version: int | None = None
    variables: dict = {}


class AbRequest(BaseModel):
    name: str
    key: str


class MetricRequest(BaseModel):
    name: str
    version: int
    metric: float


@app.get("/health")
def health():
    return {"status": "ok", "prompts": list(registry.prompts.keys())}


@app.post("/prompts")
def publish(req: PublishRequest):
    return registry.publish(req.name, req.template, req.author)


@app.get("/prompts/{name}")
def versions(name: str):
    vs = registry.list_versions(name)
    if not vs:
        raise HTTPException(404, "prompt not found")
    return {"name": name, "versions": vs}


@app.post("/render")
def render(req: RenderRequest):
    v = registry.get(req.name, req.version)
    if not v:
        raise HTTPException(404, "prompt/version not found")
    rendered, warnings = safe_render(v["template"], req.variables)
    return {"name": req.name, "version": v["version"], "rendered": rendered, "warnings": warnings}


@app.post("/ab")
def ab(req: AbRequest):
    v = registry.ab_pick(req.name, req.key)
    if not v:
        raise HTTPException(404, "prompt not found")
    return {"name": req.name, "assigned_version": v["version"]}


@app.post("/metric")
def metric(req: MetricRequest):
    registry.record_metric(req.name, req.version, req.metric)
    return {"ok": True, "report": registry.ab_report(req.name)}


@app.get("/ab-report/{name}")
def ab_report(name: str):
    return {"name": name, "report": registry.ab_report(name)}
