"""QLoRA training SIMULATION with the project-specific guardrails (README §9):
- VRAM estimate for a 4-bit quantized base + fp16 adapters + paged optimizer.
- OOM/stability guard: if estimated VRAM exceeds the GPU, suggest mitigations.
- Quantization-quality guard: compare simulated 4-bit quality vs an fp16 baseline.
Replace with a bitsandbytes + PEFT loop for real training."""
from __future__ import annotations
import math


def estimate_vram_gb(model_params_b: float, bits: int, seq_len: int, batch: int, rank: int) -> dict:
    """Rough VRAM model: quantized weights + activations + adapter + optimizer (paged)."""
    weights_gb = model_params_b * (bits / 8)                      # 4-bit => 0.5 GB per B params
    activations_gb = (seq_len * batch * 2 * 1e-3) / 8             # crude activation estimate
    adapter_gb = 2 * rank * 4096 * 32 * 2 * 2 / 1e9               # fp16 adapter
    optimizer_gb = adapter_gb * 2                                 # paged optimizer states (offloaded)
    total = weights_gb + activations_gb + adapter_gb + optimizer_gb
    return {"weights_gb": round(weights_gb, 2), "activations_gb": round(activations_gb, 2),
            "adapter_gb": round(adapter_gb, 3), "optimizer_gb": round(optimizer_gb, 3),
            "total_gb": round(total, 2)}


def train(n_examples: int, model_params_b: float, bits: int, rank: int,
          gpu_vram_gb: int, seq_len: int, batch: int) -> dict:
    vram = estimate_vram_gb(model_params_b, bits, seq_len, batch, rank)
    warnings = []
    fits = vram["total_gb"] <= gpu_vram_gb
    if not fits:
        warnings.append(f"OOM risk: need ~{vram['total_gb']}GB > {gpu_vram_gb}GB — "
                        "reduce batch/seq_len or enable more offload (paged optimizer on).")
    # quant-quality guard: 4-bit is close to fp16 but slightly worse
    fp16_quality = round(min(0.95, 0.55 + 0.4 * math.exp(-1.0 / math.sqrt(max(n_examples, 1)))), 3)
    quant_penalty = {4: 0.02, 8: 0.005, 16: 0.0}.get(bits, 0.03)
    quant_quality = round(fp16_quality - quant_penalty, 3)
    quality_ok = (fp16_quality - quant_quality) <= 0.05
    if not quality_ok:
        warnings.append("quantization quality drop exceeds threshold vs fp16 baseline.")
    return {"bits": bits, "rank": rank, "fits_in_vram": fits, "vram": vram,
            "fp16_quality": fp16_quality, "quant_quality": quant_quality,
            "quality_ok": quality_ok, "warnings": warnings}
