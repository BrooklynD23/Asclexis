<!-- Title: name the row id. Paste real output; "tests pass" with no output is not a result. -->

## Row id

<row id>

## What changed

<one to three lines>

## Test-first evidence

RED (the new test failing before the change):

```
<command and output>
```

GREEN (the same test passing after it):

```
<command and output>
```

## Real summary lines and collected-count delta

```
<real pytest / vitest / eslint summary lines>
```

Collected count: <before> -> <after> (delta <n>)

## New checks: planted violation and baseline

- Fails on a planted violation: <command and output, or "no new check">
- Passes on the baseline: <command and output, or "no new check">

## Baseline delta

<must be zero or negative; a baseline may only shrink>

## Evidence bundle

<!-- Fields are read by scripts/evidence_check.py. Text only; images, traces and HAR stay CI artifacts. -->
- CI artifact: <artifact name or artifact link, or none>
- Committed path: docs/evidence/<ROW-ID>/ (or none)

Evidence head: <full sha, optional>

## Ask-first files touched

<must be none without an owner row>

## Checks skipped and why

<none, or each skipped check and the reason>
