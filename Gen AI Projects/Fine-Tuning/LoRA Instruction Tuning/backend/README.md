# LoRA Instruction Tuning — Backend

Parameter-efficient instruction tuning (README §3). The data pipeline implements the
**real** data-safety guardrails (README §9): dedup, toxic-sample filtering, PII removal,
and train/eval contamination check. Training itself is a deterministic **simulation**
(loss curve, adapter-size estimate, instruction-following + safety-retention metrics) so the
app runs with no GPU — swap `app/trainer.py` for a PEFT/Transformers LoRA loop for real training.

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- `POST /prepare {train, eval}` → cleaned examples + safety report.
- `POST /run {train, eval, rank?, alpha?, epochs?}` → safety report + training metrics.
