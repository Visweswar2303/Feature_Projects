"""LoRA training SIMULATION (README §3). Real GPU training is out of scope for a runnable
demo, so this produces a deterministic loss curve + adapter-size estimate + safety-retention
eval from the cleaned data and hyperparameters. To run REAL training, replace `train()` with
a PEFT/Transformers LoRA loop — the data pipeline + guardrails above are reused unchanged."""
from __future__ import annotations
import math

from .config import settings


def adapter_size_mb(rank: int, hidden: int = 4096, layers: int = 32) -> float:
    """LoRA adds 2 * rank * hidden params per targeted matrix. Rough MB estimate (fp16)."""
    params = 2 * rank * hidden * layers * 2   # q_proj + v_proj
    return round(params * 2 / 1e6, 1)         # 2 bytes/param


def train(n_examples: int, rank: int, alpha: int, epochs: int, lr: float) -> dict:
    # deterministic synthetic loss curve: decays with epochs, better with more data
    base = 2.5
    curve = []
    for e in range(1, epochs + 1):
        loss = base * math.exp(-0.5 * e) + 0.3 / math.sqrt(max(n_examples, 1)) + 0.05 * (16 / max(rank, 1))
        curve.append({"epoch": e, "loss": round(loss, 4)})
    final_loss = curve[-1]["loss"]
    # instruction-following proxy: lower loss -> higher score, capped
    instruct_score = round(min(0.95, 0.5 + 0.4 * math.exp(-final_loss)), 3)
    return {
        "epochs": epochs, "rank": rank, "alpha": alpha, "lr": lr,
        "loss_curve": curve, "final_loss": final_loss,
        "instruction_following": instruct_score,
        "adapter_size_mb": adapter_size_mb(rank),
        "safety_retention": round(min(0.99, 0.9 + 0.09 * (rank / 64)), 3),
    }
