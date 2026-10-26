# Preference Tuning (DPO) — Backend

Aligns a model to preference pairs (README §3) with a preference-data bias audit and
reward-hacking detection (README §9). The audit detects length bias, sycophancy, and PII;
the DPO training is simulated (win-rate + safety retention). Real DPO would use a TRL DPOTrainer.

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- `POST /audit {pairs:[{prompt,chosen,rejected}]}` → bias audit.
- `POST /run {pairs, beta}` → audit + DPO metrics with reward-hacking flag.
