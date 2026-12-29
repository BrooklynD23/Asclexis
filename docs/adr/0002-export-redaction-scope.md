# Only the patient's own CSV and JSON exports are exempt from redaction

Status: accepted

## Owner decision quoted

Row **D3** (export redaction scope). The owner's choice: "Redact doctor summary only". The option text as presented:

> "Doctor summary goes to a third party → redact it (strict). CSV/JSON are the patient's own data export → keep full-fidelity like backups, and amend CLAUDE.md/data-privacy.md to name them as deliberate exceptions."

Row **C2-CLOSURE** (closure clause naming the routes). The owner's choice: "Add it, follow-up PR". The clause it adds, as presented:

> "only GET /export/csv and GET /export/json; no other export is exempt"

## What was decided and why

C2-CLOSURE names the routes: `GET /export/csv` and `GET /export/json` are the only exports exempt from redaction, and no other export is exempt. D3 gives the reason: they are the patient's own data going back to the patient, kept full-fidelity like backups, while the doctor summary goes to a third party and is redacted at strict.

## Precedence

The owner-decisions file wins on any difference between this ADR and it.
