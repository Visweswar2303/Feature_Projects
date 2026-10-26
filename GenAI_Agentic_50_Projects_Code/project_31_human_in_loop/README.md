# Project 31 — Human-in-the-loop approvals

Interrupt before a risky action (send email), wait for human approve/edit/reject,
then continue. The pattern that makes agents safe to deploy.

## What it teaches
- `interrupt_before` to pause the graph before a node.
- Reading the paused state, then `update_state` to edit it.
- Resuming with `invoke(None, config)`.
- Why HITL needs a checkpointer (Project 30) underneath.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- "Email my manager asking for Friday off." → approve, edit, or reject.
- Choose **edit**, rewrite the email, and watch your version get "sent".

## Mastered when…
A destructive action only proceeds after explicit human approval, and edits to
the plan take effect on resume.
