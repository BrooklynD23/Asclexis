# Every LLM call goes through ModelRunner

Status: accepted

## Owner decisions quoted

Row **D12** (opt-in cloud LLM path). The owner's choice: "Keep, harden". The option text as presented:

> "Keep the opt-in feature as a documented ModelRunner exception, but make strict redaction unconditional (remove the dev bypass; keep break-glass only with audit + UI warning). Amend CLAUDE.md to name the exception."

Row **D7** (dormant `model_selector` `llama_cpp` path). The owner's choice: "Route via ModelRunner". The option text as presented:

> "Keep the tiered-interpretation feature but rewrite it to call ModelRunner, then wire it to a route. New feature work."

## What was decided and why

Feature code reaches a language model only through ModelRunner, so provider choice stays behind one facade in `core/llm`. The opt-in cloud runner is the one named exception, and it is kept only with strict redaction on every call, with break-glass only under an audit record and a UI warning. The dormant `llama_cpp` loader is not an exception: D7 routes the tiered path through ModelRunner.

## Precedence

The owner-decisions file wins on any difference between this ADR and it.
