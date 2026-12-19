# Only the patient's own CSV and JSON exports are exempt from redaction

Status: accepted

## Owner decision quoted

Row **D3** (export redaction scope). The owner's choice: "Redact doctor summary only". The option text as presented:

> "Doctor summary goes to a third party → redact it (strict). CSV/JSON are the patient's own data export → keep full-fidelity like backups, and amend CLAUDE.md/data-privacy.md to name them as deliberate exceptions."

## What was decided and why

`GET /export/csv` and `GET /export/json` are the only exports exempt from redaction, because they are the patient's own data going back to the patient, like backups. The doctor summary goes to a third party, so it is redacted at strict. No other export is exempt.

## Precedence

The owner-decisions file wins on any difference between this ADR and it.
