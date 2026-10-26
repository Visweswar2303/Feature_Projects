# Agent-as-Judge Framework — Research Notes

> Project #46 · Category: Agent Evaluation
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
Human evaluation does not scale; LLM-as-judge does, but judges exhibit systematic biases —
**position bias** (favoring the first/second option), **verbosity bias** (longer = better), and
**self-preference** (favoring same-family outputs). A usable judge must control these and, where
possible, **ground** verdicts in verification rather than opinion.

## 2. Method
- **Pointwise**: score each criterion in a rubric `R = {accuracy, completeness, clarity}` on 1–5;
  `total = Σ_r score_r`.
- **Pairwise with position swap**: evaluate both orderings `(A,B)` and `(B,A)`. Let `w_ab, w_ba`
  be the winners. If `w_ab = w_ba` → that winner; else **tie** (position bias detected). This is the
  standard debiasing used in MT-Bench-style evaluation.
- **Verbosity control**: the clarity criterion penalizes padding; the pairwise prompt asks for the
  *better* answer, not the longer.
- **Grounding**: numeric claims of the form `X op Y = Z` are verified with the real `calculator`
  tool; a claim that fails verification is marked incorrect regardless of the judge's prose.

## 3. Implementation
`app/agent.py`: `_score_pointwise` (LLM, deterministic heuristic fallback offline), `pairwise`
(runs `_pairwise_once` twice with swapped order → `PairwiseVerdict`), `verify_numeric_claim`
(tool-grounded). The built-in subjects are **concise-correct** (`268`) vs **verbose-incorrect**
(`270`), so the harness can show the judge preferring the correct, non-verbose answer and the
verifier catching the wrong number.

## 4. Evaluation
`app/eval.py` reports: concise-right scores ≥ verbose-wrong, pairwise winner + whether position bias
was detected across the swap, and that numeric verification caught the wrong claim.

| Check | Expected |
|---|---|
| concise_right_scores_higher | True |
| position_swap_applied | True |
| verification_caught_wrong_claim | True |

Mock mode uses deterministic fallbacks so the swap/tie/verification logic is observable; real mode
uses the model for the rubric judgments.

## 5. Limitations
- The judge is still an LLM: residual bias remains; use a different-family judge where possible.
- Only arithmetic claims are auto-verified here; general grounding needs task-specific verifiers.
- Self-preference control (anonymizing authorship) is noted but not exercised in the built-in demo.

## 6. References
- Zheng et al., *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena*, 2023 (position/verbosity bias).
- Zhu et al., *Agent-as-a-Judge*, 2024.
- Related: **#44** trajectory eval, **#28** debate/critic (judge role), **#38** self-improvement (reward).
