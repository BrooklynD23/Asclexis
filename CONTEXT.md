# Asclexis

A local-first, privacy-first app where a patient imports their own lab reports, checks what was read from them, follows results over time, and asks a local assistant to explain them with citations. This file fixes the words the project uses for its own things. It holds terms and nothing else.

## Language

### People and data

**Profile**:
One person's separate space in the app. Each profile owns its own vault.
_Avoid_: user, account, patient record

**Vault**:
A profile's encrypted private store, holding that profile's medical data: what it imported and what was derived from it. It opens only when its owner unlocks it.
_Avoid_: database, storage, folder

**Document**:
One imported medical file, such as a lab report PDF, kept in a profile's vault.
_Avoid_: report, file, upload

**Extraction**:
Reading a document to pull out its results. Its output is a set of observations, each with a confidence and a place in the document.
_Avoid_: parsing, OCR (OCR is only one step of it), scraping

**Observation**:
One result read from a document: an analyte, its value and unit, its range, its flag and its date.
_Avoid_: lab value, result row, measurement, data point

**Analyte**:
The thing a lab measures, such as hemoglobin. Different labs print different names for the same analyte; the project keeps one canonical name for each.
_Avoid_: biomarker, test, marker, lab name

**Reference range**:
The low and high bounds an observation is compared against, held as numbers.
_Avoid_: normal range, normal values, limits

**Printed range text**:
The range exactly as the lab wrote it on the report, kept as text and never parsed after extraction. It is a record of what the report said, not a bound to compare against.
_Avoid_: range string, raw range

**Flag**:
The abnormal-value mark on an observation, such as H or L. Extraction reads it from the lab's printed mark; Verify may set or clear it by comparing the value with the reference range.
_Avoid_: alert, warning, abnormal status

**Verify**:
The step where the patient checks, and corrects if needed, what extraction read from a document. A verified observation is one the patient has checked against the source.
_Avoid_: approve, validate, confirm

### Explaining results

**Interpretation card**:
The on-screen card that gives the educational explanation of one result or panel. It explains and cites; it never diagnoses or advises.
_Avoid_: insight, analysis, diagnosis

**Citation marker**:
On the legacy RAG path, the `[cite:N]` mark in an answer that ties a claim to numbered source material. It is the validated marker there (owner decision D11); the agent path carries structured citations instead.
_Avoid_: reference tag, footnote, source tag

**Context label**:
A label such as `[YOUR_RESULTS:N]` or `[REFERENCE:N]` placed on the material given to the model, saying what kind of material it is. It is not a citation marker and is not validated as one.
_Avoid_: citation, citation marker

**Abstention**:
The assistant declining to answer because the evidence it can read is not enough. It counts as a correct outcome, not a failure.
_Avoid_: refusal, error, fallback

**Agent**:
The assistant's plan, act, reflect and draft loop. It is read-only over the patient's data: it can look things up and never write a clinical record.
_Avoid_: bot, autonomous agent, assistant (the assistant is what the patient sees; the agent is how it works)

### Privacy and models

**Redaction**:
Removing identifying details from text before it goes into any export except the patient's own CSV and JSON exports, or to the cloud runner. Its levels run from minimal to strict, and **strict** is the most thorough: every redacted export uses it today, and it is required for the doctor summary and for every call to the cloud runner. Only the cloud runner has a break-glass exception.
_Avoid_: anonymization, scrubbing, masking

**Break-glass**:
A deliberate, audited exception that lets text reach the cloud runner with weaker redaction than strict, or none. It applies to the cloud runner only, not to exports. It must leave an audit record and show a warning in the UI.
_Avoid_: bypass, dev flag, override

**ModelRunner**:
The one entry point through which feature code asks a language model for text. The opt-in cloud runner is the one named exception.
_Avoid_: model client, LLM wrapper, inference call

**Provider**:
A concrete engine that runs a model behind ModelRunner, such as the default local one or a local Ollama daemon.
_Avoid_: backend, model, runner

**Glossary**:
Not this file. In the code, "glossary" already names a module of plain-language definitions of medical terms. Call this file "CONTEXT.md" or "the project glossary".
_Avoid_: bare "glossary" for this file; say "CONTEXT.md" or "the project glossary"

### How the work is governed

**Owner decision**:
A recorded choice by the repo's owner, kept with its row id in the owner-decisions file. It outranks any other document that differs from it.
_Avoid_: preference, requirement, convention

**Queue row**:
One unit of planned work in the build queue, with its own id, files and gates.
_Avoid_: ticket, task, issue

**Licence**:
The set of files a queue row permits a change to touch. A change to any other file is not covered by it.
_Avoid_: permission, scope, allowlist

**Baseline**:
A recorded snapshot of the current state that later work is measured against: the posted backend test count, or the recorded list of existing violations a check tolerates so that only new ones fail.
_Avoid_: threshold, target, golden file

**Ask-first file**:
A file where a change needs the owner's say-so before it is made, because it carries a medical-safety, privacy, authentication or encryption guarantee.
_Avoid_: protected file, locked file, sensitive file
