# Backend import layers are enforced by an AST test

Status: accepted

## Owner decision quoted

Row **AGENTIC-UP-Q2** (2026-12-08, Phase 1 agentic-upgrade audit Q2). The owner's choice: "AST pytest + allowlist (Recommended)". The option text as presented:

> "Option (a): an AST pytest with a shrinking allowlist and custom fix messages, no new dependency (matches the existing callgraph guard). Queue row AGU-LAYERS."

## What was decided and why

The backend import layers (api, then modules, then core, then models) are checked by a pytest that reads the code's syntax tree, with an allowlist of existing violations that is only allowed to shrink. It adds no new dependency and follows the existing callgraph guard.

## Precedence

The owner-decisions file wins on any difference between this ADR and it.
