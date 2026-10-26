# QLoRA on Consumer GPU — Backend

Fine-tune a large model on one GPU via 4-bit quantization + LoRA adapters (README §3).
Data-safety pipeline (dedup/PII/toxic/contamination) is real; training is a **simulation**
with project guardrails (README §9): VRAM estimate + OOM guard, and a quantization-quality
guard comparing 4-bit vs fp16. Replace `app/trainer.py` with a bitsandbytes + PEFT loop for real training.

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- `POST /run {train, eval, model_params_b, bits, rank, gpu_vram_gb, batch_size}` →
  `{data_report, training:{fits_in_vram, vram, fp16_quality, quant_quality, warnings}}`.
