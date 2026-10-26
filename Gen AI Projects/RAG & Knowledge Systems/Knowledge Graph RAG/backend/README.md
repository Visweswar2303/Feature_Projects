# Knowledge Graph RAG — Backend

Builds an in-memory knowledge graph from text (triple extraction), links query entities,
retrieves a k-hop subgraph, and answers multi-hop questions (README §8). Guardrails:
entity-level ACL in traversal, relation-hallucination check (answers only cite evidenced
edges), injection scan (README §9).

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env         # set LLM_API_KEY for LLM triple extraction + answers (optional)
uvicorn app.main:app --reload --port 8000
```

- `POST /ingest {text, access_level}` → builds nodes + edges.
- `POST /ask {question, access_level_max}` → entity-link → k-hop subgraph → grounded answer + verified relations.
- `GET /entity/{name}` → neighbors.

Triple extraction: Claude when `LLM_API_KEY` set, else a dependency-free SVO pattern extractor.
Embeddings (entity linking): local `BAAI/bge-small-en-v1.5`.
