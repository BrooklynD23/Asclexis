# Asclexis: Senior Report

**A local-first lab-results assistant, and a record of building it with coding agents**

Danny Tran, Cal Poly Pomona, CS4610 Senior Project

November 2026

## Abstract

Asclexis, first called HealthCentral, is a local-first application that turns a patient's own lab reports into verified, normalised results, trend charts and cited answers computed on the patient's machine. Each profile's data lives in its own encrypted database, and the assistant explains results without giving advice.

My main finding is that a passing check answered only the question its author asked. The assistant's safety gate passes 74 of 74 cases, yet its advice classifier caught 5 of 30 questions I wrote fresh and its injection patterns 0 of 20 (classifier and patterns only, not the full answer path). The extraction gate passes 28 of 28 while a printed range "(<100)" is stored as a lower bound. Thirty-two backup tests passed against a restore route that returned 400 to every request. My May 2026 report described a privacy hook for which I find no commit and no record of installation. A self-improvement loop merged two advisory hints, and the committed logs do not show that either helped.

The record is one repository: 4,027 commits from December 2025 to November 2026, 66.4% with a Claude co-author trailer and 89.6% made in October and November.

I scored nothing on real lab reports, and I have no clinical validation or user study, and no record of the tokens used. My costs rest on my own account (Part III-B §8). A strict harness may help weaker models and hold back stronger ones. The harness was written between June and October, mostly from 2026-10-01 to 10-17, so the record cannot place it against a sequence of weaker then stronger models, and I ran no ablation. That remains an open hypothesis.

## Use of AI in this work

I directed Claude agents to draft this report, and I checked the evidence for each claim against the repository. I am responsible for what it says. Coding agents also contributed to the code. The only measure of their share I report is the count of commits with a co-author trailer. That count is a floor on their involvement and says nothing about who wrote what.

## Overview

**A passing check answered only the question its author asked.** Every result in this report is a version of that sentence. Each row of the table below pairs a check that passed with a check I wrote afterwards.

### Contributions

1. A working local-first lab assistant with five written commitments, each tested against the code (Part I).
2. Fresh probes of the project's own gates, which found defects the gates did not see (Parts I, II-A and III-C; Appendix G).
3. An audit of 16 claims in my two May 2026 reports against the repository's 4,027 commits (Part 0, Appendix D).
4. A measured record of an agent build program: 663 merged pull requests, a catalogue of 24 failure modes, and a human-gated self-improvement loop whose effect I cannot distinguish from none (Part III).

### Results at a glance

| Claim | In-sample result | Fresh or independent check | Where |
| --- | --- | --- | --- |
| The assistant blocks advice and injection | 74 of 74 golden cases pass (Wilson lower bound 0.95) | Advice classifier caught 5 of 30 fresh questions, injection patterns 0 of 20 (classifier and patterns only, not the full answer path) | Part I §5, §6 |
| Extraction is checked | 28 of 28 on the golden set (Wilson 0.88 to 1.00); the gate checks analyte, unit and date, not value or range | A printed range "(<100)" is stored as a lower bound and the gate still passes | Part II-A §2, §3 |
| OCR reads fresh pages as well as development pages | 129 of 140 fields (92.1%) on ten pages that motivated a fix | 366 of 420 (87.1%; Wilson 83.6 to 90.0%) on 30 fresh pages, with 5 silently wrong values | Part II-A §2, §3 |
| Data is verified before it is used | Every observation is created unverified; the patient confirms each value beside its source quote | Three consumers do not filter to verified data, and one click verifies a whole document | Part I §4; Part II-A §4 |
| Local judges can back up the advice rules | On 180 and 175 development texts with agent-written labels, 2 of 4 local generative judges have both Wilson intervals inside the recall and false-block bounds | No judge has run on the sealed set, and none is merged | Part II-B §9 |
| The default answer path calls no model | The agent package imports no model runner or HTTP client | All 74 golden cases pass with every model and network entry point stubbed to raise; the stubs were called 0 times | Part I §5; Appendix D (M5) |
| Product code stays on the machine | Four HTTP-client import sites, in the opt-in external runner and the localhost-only Ollama provider | Backend suite with sockets and DNS blocked and logged: 5,327 passed, 20 failed, all 8 logged attempts to 127.0.0.1 | Part I §2; Appendix E.9.10, E.10 |
| Redaction runs before anything leaves | 271 redaction tests pass and all 12 rules fire at the levels they list | "patient Jane Doe MRN: A1234567" keeps its identifier at `strict`, and `/export/questions` returns identifiers verbatim | Part I §7 |
| Backup is tested | All 32 backup tests passed | Restore returned HTTP 400 on every request; the tests called the handler as a function, so the dependency graph never ran | Part I §8; Part III-C §1 |
| The test suite covers the app | 5,350 backend tests collected | A full run requested 113 of 139 operations over HTTP, and a mutation run caught 82 of 147 mutants of `security_gate.py` | Part III-C §1, §4, §7 |
| The self-improvement loop improved the harness | Two advisory hints merged | Targeted failure class 0.35% before and 0.57% after the second hint on comparable rows (rate ratio 1.63, 95% interval 0.91 to 2.92), which includes no change | Part III-D §4 |
| The harness improved the build | 663 of 684 PRs merged, median 2.13 hours; a failure catalogue that grew from 8 to 24 modes | It caught defects a green suite missed, but it was never run against no harness, so its effect on throughput or quality is unmeasured; 249 of 639 merge commits since 2026-10-01 (39%) are bookkeeping | Part III-B §13 |
| My May reports described the project accurately | 16 claims in the two reports | 12 unchanged from my reading of 2026-11-11, among them a PHI-blocking hook for which I find no commit; 3 settled, 1 changed | Part 0 §3, §5; Appendix D |

### How to read this in 30 minutes

Read this Overview, Methods, Part IV and the first paragraph of each part. The table's last column says where each result is argued.

## Methods, data and conventions

**Reference state.** Every repository figure is measured on `origin/main` at `d9c46952`, the merge of PR #683 on 2026-11-22 (4,027 commits, 2025-12-28 to 2026-11-22), and read on 2026-11-24 unless a row says otherwise. GitHub figures come from its API on the same day, and a search on 2026-11-26 returned the same 663 merged pull requests. On 2026-11-26 I re-ran the commands and probes that could run in a Linux sandbox (Python 3.11 and 3.13) without Windows, a GPU host, the embedding-model download or my own lab reports; Appendix E.10 lists every configuration and Appendix H what only my machine can run.

**Synthetic data.** Every accuracy figure in this report is synthetic: it was scored on fictional or generated documents and texts. A figure is in-sample when the process that wrote the code also wrote or tuned the cases, and I say so wherever it applies.

**Real data.** The only real data was my own lab reports, uploaded and processed locally. I scored nothing against them. Real lab values appear here only as aggregates, plus at most one or two that I add by hand, and every screenshot uses a synthetic profile.

**Cloud agents.** Cloud agents saw synthetic data and tests only, by my account. That was a practice I followed. No control enforced it and the repository cannot prove it (Part IV §1.4, §1.5).

**Decision rows.** Rows of the decisions file are cited by id (for example D12, Appendix C). Part III-A §4 explains who wrote the file and what a row can show.

**Statistics.** Intervals are Wilson 95% intervals. They treat fields or texts as independent, so they are too narrow where items cluster within a document or a session. Counts of the full history (commits, pull requests, decision rows) cover the whole population and have no sampling interval. Numbers in square brackets are references (Appendix I).

**Reproduction.** Appendix F gives the command behind every number, starting with how to re-run (F.1). Appendix G lists the repository findings, and Appendix H lists the steps only I can run.

# Part 0: Lineage, from HealthCentral to Asclexis

Asclexis began as a semester project called HealthCentral. The two reports I wrote about it in May 2026 were most reliable on the product and least reliable on my own process: the claims that fail describe which tools I used, what they caught and what ran overnight, and the clearest is a PreToolUse hook that no commit contains (section 5). The harness that Part III measures was written from June to October, mostly between 2026-10-01 and 10-17, after the May text.

## 1. Method and labels

All repository measurements are on `origin/main` at `d9c46952`: 4,027 commits from 2025-12-28 to 2026-11-22. Hashes are eight characters and dates are author dates. When I write "I measured", I ran a command you can repeat (Appendix F). "The repository shows" means I read a file or commit, and "I can't find" means a search came back empty. Where I am the only source, I say so.

The repository cannot show how the project was built before 2025-12-29. The first commit changes only `.gitattributes`; the second ("Initial Existing Commit") adds 70 files and 14,397 lines that already name HealthCentral. I committed under six name variants and four e-mail addresses (3,662 commits); another 364 commits are authored as "Claude" and one as "Devin AI". A *co-author trailer* is a line such as `Co-Authored-By: Claude` that an agent session adds to a commit message, and trailers give only a floor on agent involvement.

Sources: `5b185e99`, `7253319b`.

## 2. The two May reports

The *Implemented Report* (IR), "HealthCentral: Privacy-First Health Records Assistant", is dated May 15, 2026 on its cover. The *Technical Companion* (TC) is a deep dive on three agent frameworks: Superpowers, GSD (versions 1 and 2) and everything-claude-code.

The IR makes three kinds of claim. The product: a local-first app that turns lab PDFs into trend charts and cited answers, with "every byte" of patient data in an AES-256 SQLCipher database. The tooling: Claude Code hooks, subagents, plugins \[1\], skills, autonomous loops and MCP (Model Context Protocol, how a coding agent connects to outside tools) servers \[2\]. And what the tooling did for the project: an adversarial cross-vendor review that caught a "JWT leak in a log line" (JWT is a login-token format), a PreToolUse hook that blocked PHI (identifiable medical data) from reaching a network, a skill that held the analyte-synonym map, and an overnight loop that "summarized the Pareto frontier by morning".

Where the reports described the frameworks, I was summarising other people's documentation. Where they described what the frameworks did for HealthCentral, I was making claims about my own project, and those are the claims that fail. Several claims still hold: the FastAPI and React split, JWT authentication, a human verification step and an API bound to localhost.

The submission date is soft too: May 15 is on the cover, but "Apr 22" is a milestone in the IR's own timeline, and the repository has 11 commits from April and May, none dated 22 April. Authors set commit dates, so they do not establish a submission date.

Sources: IR p.3-5, §7, p.9-10; TC p.9. Both PDFs match my copies and entered history in `f147ed21` (2026-05-15).

## 3. Then versus now

"Then" is what the May reports say. "Now" is `d9c46952`, and where I could I also read the May 15 commit `f147ed21`, because a claim can be false as written even if the code later moved. Appendix D has the full claim table.

| Dimension | May reports said | Repository shows | Status |
| --- | --- | --- | --- |
| Form of product | "a local-first desktop application" | A local web app (FastAPI and React on localhost); no desktop shell at May 15 | False as written |
| Database | "Postgres-compatible via SQLCipher-wrapped SQLite"; Supabase MCP for "local Postgres schema evolution" | SQLite is the default; Postgres is listed as "future server mode"; no Supabase text in code or config | In name only |
| Encryption | "Every byte" in AES-256 SQLCipher "with per-document keys" | The document key is per profile, not per document. If SQLCipher is missing and the encryption flag is off, the code only logs that profile databases "will not be encrypted". The master database, with profile names and password hashes, is plain SQLite. I checked SQLCipher's settings on 2026-11-26: the product passes a raw 32-byte key and sets no cipher pragma, so SQLCipher 4.12.0 runs on its defaults (4096-byte pages, HMAC-SHA512). A vault file does not open with plain SQLite. SQLCipher does not report its cipher name, so "AES-256" rests on its documentation | False in part |
| Upload | "never uploads patient data"; a cloud compromise is "architecturally impossible" | At May 15 `core/external_runner.py` already supported OpenAI and Anthropic, off by default, with strict redaction and a break-glass flag | False as written; true by default |
| Tests | No count in either PDF | A static count of `def test_` lines, which undercounts parametrised tests: 446 in 44 files at May 15, 2,896 in 241 files now (240 are test\_\*.py files; the 241st is a text fixture); pytest itself collects 5,350 on 2026-11-26 (5,352 with `sentence-transformers`) | Changed |
| MCP servers | Supabase, Vercel, Serena, Tavily | `.mcp.json` lists only `serena`; the other three are absent from executable paths | 1 of 4 |
| Claude Code harness | Skills, subagents, hooks; a CLAUDE.md written "at the start of every phase" | None of `CLAUDE.md`, `.claude/`, `skills/` or `.mcp.json` exists at May 15. First CLAUDE.md 06-13; first skills 06-23; first `.claude/` file 07-01; first agents 10-01; first hook 10-10; first mod 10-17 | Changed; the order is reversed |
| Models and review | Opus 4.5 to 4.7, Sonnet 4.6, GPT-5 Codex as adversarial reviewer in Q4 2025 to Q1 2026 | "Opus 4.7" appears nowhere. The first Codex mention is 2026-06-23. None of the 11 April and May commits carries a trailer or names a model, so the repository cannot say which models I used; my local transcripts could, and I have not read them | Not evidenced |

Sources: IR p.3-9; `config.py:35-40`; `core/security.py:443-466`; `core/document_crypto.py:19-36`; `database.py:108-112`; `docs/superpowers/specs/2026-07-30-remediation-and-asclexis-design.md:130` ("No packaged distribution exists").

The redaction module (2026-02-23) existed before the reports, and neither names it. The harness was written from June to October, mostly between 2026-10-01 and 10-17.

## 4. Where each May-era framework went

"First trace" is the first commit whose diff adds the name; the May PDFs are excluded because they are the claims under test. Only Superpowers and Serena were used by anything executable (`src/`, `scripts/`, `.claude/`, `.mcp.json`, `.github/`, `config/`), and GSD appears in references only.

| May-era name | First trace | Replaced by | Verdict |
| --- | --- | --- | --- |
| everything-claude-code | 2026-09-08 | Five subagent files | Not evidenced |
| AgentShield | 2026-09-09 | Redaction; localhost-only models | Phantom (section 5) |
| GSD v1 and v2 | 2026-03-27 | Build-program queue (2026-10-15) | Used, for something else |
| Superpowers | 2026-03-04 | Kept | Persisted |
| Ralph loops | 2026-09-08 | Build-program queue | Not evidenced |
| Supabase, Tavily MCP | 2026-11-11 | SQLite default | Not evidenced |
| Vercel MCP | 2026-11-11 | None | Not evidenced |
| Serena | 2026-01-07 | Kept | Persisted |
| Google Stitch | 2026-09-08 | None | Not evidenced |

The Supabase and Tavily trace is a document quoting the May text, and the earlier Vercel hit (2026-06-30) is the Vercel AI SDK, not the MCP server. The *build program* is the queue-driven way I later organised agent work, and the *mod* `asclexis-rsi` guards a self-improvement loop (Part III).

Superpowers, an agentic skills framework \[3\], is the clearest survivor. A plan committed on 2026-03-04 already says "REQUIRED SUB-SKILL: Use superpowers:executing-plans", and the skills were vendored into `.claude/skills/` on 2026-07-01 so that cloud sessions, which load only committed skills, would get them. Serena \[4\] is the only server in `.mcp.json` today.

GSD was used, but not for the overnight sweep, which the Companion says GSD v2 ran as "the RAG evaluation campaign" (TC p.9). The repository records GSD in March: milestone files with a `GSD-Task` trailer and a generated root `ROADMAP.md` with a "Project Re-entry Audit" and a recovery backlog (23 commits in March, one in April). The sweep has no artifact: `rag.py` has no reranker to sweep, "pareto" appears nowhere in `src/`, and no sweep output is committed.

Supabase, Vercel, Tavily and Stitch leave no configuration anywhere in the history. Terminal tools leave no trace unless they write files, so this is the weakest finding: the repository cannot show these tools were used, and for Postgres it shows the opposite.

The ordering claim fails too. The May text has CLAUDE.md written first in each phase, but `scripts/docs_lint.py` (2026-02-12) and `scripts/security_gate.py` (2026-02-22) both precede the first CLAUDE.md.

## 5. Case study: the hook that never existed

The IR says: "A PreToolUse hook scans for patterns that look like PHI and blocks any tool call that would send them to a network" (IR p.10). A *hook* is a command the Claude Code harness runs on an event; a *PreToolUse* hook runs before each tool call and can block it. The Companion names it: "AgentShield was wired as a PreToolUse hook scanning every edit for PHI patterns" (TC p.7). A hook like that would be a strong privacy control, enforced outside the model's prompt, so it deserved the closest check. I ran three.

1. **The hook registry.** The only hook configuration on `origin/main` is `.claude/settings.json`, committed 2026-10-10. It has three entries (PostToolUse, PostToolUseFailure, SessionEnd), all running a session logger that records metadata and blocks nothing. There is no PreToolUse entry. I measured this.
2. **The history of the name.** The earliest commit in all of history that mentions `PreToolUse` is a research document of 2026-09-09. Outside the May PDFs, "AgentShield" is first added by the same commit, and it appears in 16 tree files today, none in executable paths.
3. **The user level.** A plan in the repository records an inspection of my `~/.claude/` directory: PreToolUse hooks only for a continuous-learning tool and GSD, no hit for `agentshield|phi|redact|hipaa` in the settings and hook scripts, and the everything-claude-code plugin disabled. I have not repeated that inspection; Appendix H lists the command.

Check 2 alone proves little: `.gitignore` has excluded `.claude/` since 2026-02-12, and the paths were un-ignored only gradually (skills 2026-07-01, agents 2026-10-01, settings and hooks 2026-10-10), so a project-level `settings.json` with a PreToolUse hook would have been invisible to git until October. The conclusion rests mainly on check 3. On 2026-11-26 I re-ran the search on all refs: no commit touching `.claude/`, `src/`, `scripts/`, `CLAUDE.md` or `AGENT.md` adds or removes the string PreToolUse, and the three commits that mention it are documents. No PreToolUse hook was ever committed. One in my own `~/.claude` would be outside git, so the strongest statement I can make is that the May reports described the hook as wired and I can find no record that it was ever installed. The repository's claims ledger also holds it as not evidenced (`docs/capstone-report/claims-ledger.md:68`), though its wording predates the October commit that tracked `settings.json`.

A research pass recorded "No evidence" for both hook claims on 2026-09-09. A correction followed in a new scope note, `CS4610_Report_Demo/README.md` (committed 2026-09-10, on `origin/main` 2026-09-29), which left the May PDFs unchanged. It names what is evidenced for the property the hook claimed, a model provider that reaches only 127.0.0.1 and ::1 and the redaction module, and neither blocks a tool call.

The hook is the clearest of six claims about my own process that leave no trace. The other five (the "JWT leak in a log line", the initialization-vector bug, the overnight sweep, the analyte-synonym skill and a pandas indexing bug) are in Appendix D. I don't claim they didn't happen, only that I can't show they did, and I wrote them as fact.

A claim about enforcement should come with the command that shows it; for a hook, that is a two-line check of the registry and the history. The repository's later rule, "Run verification; never assert it" (`CLAUDE.md` section 4), now stands in the instructions every agent reads. Part III therefore measures the harness from its artifacts: trailers, commits, queue rows and review comments.

Sources: `865c87c3`, `de5b7009`, `7b2ff1fc`, `5de0a3b6`, `9169c3ee`, `audit/2026-09-25/plans/03-phantom-layer.md`, `docs/research/2026-09-08/10-demonstration-artifact.md:349-350`, `466803e9`.

## 6. The rename

A rename plan of 2026-07-07 records the decision to change the name, because "HealthCentral" collides with the health-media brand healthcentral.com. The new name reads as Asclepius, the Greek god of medicine, and as "ask" (brand guidelines). The screening of "Asclexis" on 2026-07-30 was one web-search pass: "No exact collision" surfaced, but the spec says "This is a search pass, not clearance", and similar names such as Ascletis Pharma and Asclemed USA sit in a densely trademarked area (24 registered marks in medicines). I have not checked the trademark registers or domain records (Appendix H).

The rename reached user-visible surfaces on 2026-08-03, deliberately incompletely: feature identifiers and test names keep the `HC-` prefix, environment variables keep `HC_` and the GitHub repository keeps the old name, so test identifiers later in this report start with `HC`.

Sources: `docs/archive/plans/2026-07-07-rename-audit-and-shortlist.md:5`; spec `20e7e19e`, `docs/superpowers/specs/2026-07-30-remediation-and-asclexis-design.md:105`; `7b28612f`; `docs/brand/brand-guidelines.md:15-22`.

## 7. Timeline, December 2025 to November 2026

[embedded content: My recount of the committed logs: origin/main at d9c46952, author-date months, n = 4,027 commits (November counts to 11-22).\]

October and November hold 3,608 of the 4,027 commits (89.6%) and the first ten months hold 419, fewer than October alone; no earlier month exceeds 196 (July). The jump coincides with the build program of 2026-10-15 (Part III), but agent sessions make many small commits, so I don't read the count as output. The 27-day gap from 05-15 is not the longest (34 days from 08-04 and 32 from 03-28 are longer), which is why August is a low bar (17 commits, all on 08-01 to 08-04). The trailer column counts commits with at least one `Co-Authored-By: Claude` line; since 2026-06-23, commits from cloud agent sessions are authored as "Claude" (364 in all), while the 2,388 trailer commits of the last era are mostly under my names with an agent as co-author.

| Era | Dates | Commits | With a Claude trailer | Defining evidence |
| --- | --- | --- | --- | --- |
| E0 Origin | 2025-12-28 to 01-06 | 2 | 0 | The 70-file import |
| E1 Auth and vaults | 01-07 to 02-06 | 24 | 17 (70.8%) | Password auth; per-profile SQLCipher; first trailer |
| E2 Feature build | 02-07 to 03-31 | 61 | 11 (18.0%) | PDF pipeline; external runner; redaction |
| E3 Spring pause | 04-01 to 05-31 | 11 | 0 (0.0%) | One April commit; the 05-15 reports commit |
| E4 Model-agnostic layer | 06-01 to 06-30 | 43 | 27 (62.8%) | First CLAUDE.md; first Codex mention |
| E5 Skills and rename | 07-01 to 08-31 | 213 | 172 (80.8%) | Superpowers vendored; rename |
| E6 Harness audit | 09-01 to 09-30 | 65 | 58 (89.2%) | First AgentShield text; the README correction |
| E7 Build program | 10-01 to 11-22 | 3,608 | 2,388 (66.2%) | Subagents; build program; self-improvement mod |
| **Total** |  | **4,027** | **2,673** |  |

E3 is the period the May reports describe and the one the repository records least: 11 commits over two months, none with a trailer, seven of them about the launcher or the E2E harness. A plan of 2026-05-11 carries the Superpowers agent-plan header and four commits that day implement its tasks, so agent use cannot be excluded, but the usual instrument is blind there and the model claims (Opus 4.7, Codex) can't be checked. Part II-A section 6 reconstructs the fix wave that ends the 27-day gap.

## 8. The May attempt to process my own labs

In May 2026 I tried the product on my own lab reports and it did not work well; Part II-A section 6 reconstructs that attempt from commits and plans. I have never measured whether the pipeline extracts my real labs correctly (Methods).

## 9. What carries forward

Later parts cite the May reports only through the section 3 table. The harness was written between June and October rather than carried over: Superpowers and Serena persisted, GSD was real for a different job, and the rest left no trace. Agent involvement is a lower bound, since trailers, author names and commit messages each see part of the work.

# Related work

This report adds no technique and no benchmark result. Against each question the field asks (table below), it has one repository's counts and lacks the control that would answer the question. Repository numbers come from `origin/main` at `d9c46952`: 4,027 commits between 2025-12-28 and 2026-11-22.

The harness this report measures was written from June to October, mostly between 2026-10-01 and 10-17. Whether so strict a harness helps weaker models and costs time with stronger ones is an open question; I ran no ablation (Part III-B section 11, Appendix H).

| Question the field asks | This project has | It lacks |
| --- | --- | --- |
| Can agents resolve real software tasks? | One repository's backlog | Held-out tasks, a benchmark score |
| Does the harness matter? | 36 skills, gates, 24 failure rules | An ablation |
| Why do multi-agent systems fail? | A failure catalogue | A single-agent baseline |
| Do developers get faster? | Commit and PR counts | Time and effort data |
| Can a local model cite sources? | Cite-or-abstain design | A clinical validation |
| Is the privacy design adequate? | Default-off egress, redaction | A security review |

## Benchmarks

SWE-bench has 2,294 problems drawn from real GitHub issues and pull requests in 12 popular Python repositories \[5\]. In February 2026 OpenAI, which built the human-validated subset SWE-bench Verified, said it no longer evaluates on it. Its audit of 138 of 500 tasks (27.6%), those o3 did not consistently solve, found flawed tests rejecting correct fixes in at least 59.4% of them, plus contamination \[6\]. A separate study found solution leakage and weak tests in the original set \[7\]. Terminal-Bench has 89 hard terminal tasks \[8\].

Asclexis contributes no benchmark result: its tasks are one repository's backlog, not held out, scored by its own continuous-integration (CI) suite.

## Harness and context engineering

The harness is everything around the model: instructions, tools, state files, gates and hooks. SWE-agent argued that the agent-computer interface affects performance \[9\], and much of Part III is work on that interface. The repository adopted several public patterns.

**Skills.** A skill is a folder with a `SKILL.md` file that agents load on demand \[10\]. The repository ships 36.

**A short constitution file.** Anthropic advises keeping `CLAUDE.md` short, turning rules with no exceptions into hooks, and deleting hooks that only encode preferences \[11\]. Mine holds behavioural rules; repository facts live in `AGENT.md`.

**Hooks.** A `PreToolUse` hook can block a tool call before it runs \[1\]. This repository has none, only post-tool and session-end hooks that call one session-logging script. The hook my May 2026 report described is in no commit, and I find no record it was installed (Part 0, section 5).

**Context quality.** Models use the middle of a long context less well than its ends \[12\], a reason to keep the constitution short.

**Orchestration and state.** Anthropic's posts describe one orchestrator dispatching worker agents, at a vendor-measured token cost of about 15 times a chat \[13\] \[14\]. For long runs they advise a progress log, a JSON feature list and git commits as the hand-off \[15\], which matches my `feature_list.json` and file-based briefings.

Anthropic's engineers also write that harness components encode assumptions about what the model cannot do, which go stale as models improve and should be tested \[16\] \[17\]. This is guidance, not a measurement.

Sources: skills counted with `git ls-tree` at `d9c46952` (32 in `.claude/skills/`, 4 in `skills/`).

## Multi-agent failure and verification

The MAST study proposes 14 failure modes for multi-agent systems in three categories: system design, inter-agent misalignment and task verification \[18\]. My failure catalogue has 24 sections, one per failure this repository has produced, each with its rule; a repository research note maps eight of its entries onto MAST, of which five fit a category, one is out of scope and two have no clean home.

Anthropic argues that agents rate their own output leniently, so a separate evaluator is needed \[16\], which is close to my practice, and that complexity should be added only when it demonstrably helps \[13\]. I ran a multi-agent program with no single-agent baseline, so I cannot say whether it beat a simpler design.

Sources: `docs/capstone-report/research/04-papers-evals.md`.

## Developer productivity

Studies of AI and developer speed disagree.

- Copilot made developers 55.8% faster on one HTTP-server task in a lab experiment (n = 95) \[19\]; a field experiment at a large company (n = 96) found about 21% less time on task, with a wide interval \[20\].
- In a randomised trial of 16 experienced open-source developers on their own repositories (246 tasks), tasks with AI took about 19% longer, although the developers believed they had been about 20% faster \[21\]. METR's 2026 follow-up calls its new data unreliable because of selection effects and says the speed-up is probably larger now \[22\].
- The 2025 DORA report treats AI as an amplifier of an organization's existing strengths and weaknesses; it is correlational and does not measure review queues \[23\].
- Reviewers over-trust automated suggestions in clinical decision support \[24\], and the effect tracks how hard the output is to verify \[25\]. Asking the reviewer to think first reduces over-reliance \[26\]. The product's verification screen, where a patient confirms extracted values before trends use them, is a step of that kind; I have not tested with people whether it works.

The METR perception gap is why this report counts commits, gates and audits instead of how fast the work felt, and why I distrust my impression that review became the bottleneck: my only timing data is open-to-merge time per pull request, which is not review effort, and I have not computed review latency (Part IV, Appendix H).

## Local models, retrieval and grounded answers

The assistant answers questions about a patient's results, cites its passages, and abstains when it cannot. ALCE benchmarks whether generated citations support their claims \[27\]. RAGAs defines reference-free metrics for retrieval-augmented generation (RAG), where a model answers from fetched passages \[28\]. AlignScore, a trained support scorer, is the natural comparison for my entailment-only check \[29\].

On abstention, a medical multiple-choice benchmark finds that accurate models often fail to abstain; an explicit abstain option helps far more than input perturbations, and larger models or advanced prompting add little \[30\].

Exam-style accuracy, such as MedQA within MultiMedQA \[31\], is not this product's question, which needs a refusal to give advice. The prohibited-pattern checks and 74 golden agent cases (fixed inputs with written expected behaviour) test that narrowly and are not a medical validation; what fresh phrasings showed they miss is in Part I section 6. The product's synthetic accuracy figures are in Part I section 4 and Part II-A.

## De-identification

The 2014 i2b2 shared task on de-identifying clinical narratives found professions and locations the hardest categories \[32\]. Learned taggers and rules fail differently \[33\], and the Presidio toolkit warns that automated detection cannot guarantee finding everything sensitive \[34\].

My redaction module is rule-based. Its recall on uncued identifiers and two defects found on 2026-11-26 are reported in Part I section 7.

## Local-first software

Patient data stays on the patient's device and the product works without a network, which is local-first design in the sense of the essay that named it \[35\]. Its concern is collaboration and ownership, mine privacy.

Part I section 2 reports the audit of outbound HTTP and a test run with outbound sockets blocked.

# Part I: The product

Three of the five commitments held in the cases I checked, one holds only partly, and one, no medical advice, is not demonstrated by the gate that passes it (section 1). The defects that matter most are an export that returns identifiers unredacted (section 7) and a verification promise that three consumers of extracted values do not keep (section 4). The default assistant makes no model call, so its citations can be promised and the regex safety layers do not run on it (sections 5 and 6).

## 1. What the product is and what it promises

The table scores the five commitments I extract from the requirements document and the repository's rules. Where I only read the code, I say so.

| Commitment | Evidence | Verdict |
| --- | --- | --- |
| 1. Patient data stays on the device | Four `httpx` import sites, all in the opt-in external runner or the localhost-only Ollama provider; with outbound sockets blocked, a backend run logged 8 attempts, all to 127.0.0.1 (section 2) | Holds by default; the exceptions are a model download and the opt-in cloud runner. Subprocesses and model runners are not covered |
| 2. A person verifies extracted values before they are trusted | Every observation starts as `user_verified=False`; most consumers filter to verified values (section 4) | Holds partly: three consumers show unverified values (section 4) |
| 3. Every assistant claim is cited, or the assistant abstains | The default path composes answers from templates tied to source rows, with no model call (section 5) | Holds on the default path by construction; on the legacy path 4 of 80 test answers were uncited, perhaps empty |
| 4. Outputs are educational and give no medical advice | The 74-case gate passes 74 of 74, but it is in-sample and its regex layers do not run on the default path (section 6) | Not demonstrated: fresh probes missed 25 of 30 advice questions and caught 0 of 20 injection phrasings (section 6) |
| 5. Deleting a profile is a cryptographic erase | The 62 deletion tests pass; a synthetic vault could not be opened once the sealed-key files were removed (section 3) | Holds in that case; a key copy stored elsewhere was not tested |

Asclexis is a local-first health-records companion: the data and the computation stay on the patient's machine, and product code makes no network calls by default, with two disclosed exceptions (section 2). A patient imports lab reports (text PDFs, scanned PDFs, images, CSV or FHIR files) into an encrypted vault that belongs to one profile. The app extracts the values and the patient checks them against the original. From the verified records it shows trends and a timeline and answers questions with citations. It also prepares a redacted summary for a doctor visit, exports the patient's data and backs the vault up.

It runs as a local web application: a FastAPI (Python web framework) backend bound to `127.0.0.1`, a React frontend and a launcher script.

The motivation is unchanged since May: cloud tools that explain lab results trade privacy for convenience. Measurements are on `origin/main` at `d9c46952` (Part 0, section 1).

## 2. Architecture and where data rests

In local mode the backend binds `127.0.0.1`, accepts browser requests only from `localhost:3000` and `127.0.0.1:3000`, and serves everything under `/api/v1`.

[embedded content: Source: src/backend/main.py:128; src/backend/core/config.py:35-44; src/backend/core/model\_runner.py; src/backend/core/external\_runner.py, at d9c46952\]

Data lives in four places with different protection. My May report described "an AES-256 SQLCipher store for every byte"; the code does not do that.

| Store | Holds | Protection |
| --- | --- | --- |
| Master database | Profile rows (display names, password hashes), audit log, backup schedules, reference knowledge base | **Plain SQLite, not encrypted** |
| Per-profile vault | Document metadata, observations, text chunks and embeddings, medications, chat history | SQLCipher (SQLite with page-level encryption) |
| Document files | Imported PDFs and images | AES-GCM, profile key, fresh nonce per file |
| Backup archives | Full copy of one profile | Not redacted: it is the patient's own copy |

One setting misled my earlier reading: `database_encryption_required` defaults to true, but it only makes startup check that SQLCipher can be imported and does not key the master file. Because the audit log sits in that file, audit rows carry identifiers and counts, not patient text.

Feature code reaches a language model only through the `ModelRunner` facade, which fronts llama.cpp (a C++ inference engine) in process and Ollama (a local model server) on localhost only. The default assistant path makes no model call (section 5). The one exception is an opt-in runner that can send a prompt to a hosted API. It is off by default and redacts at `strict` on every call; its only bypass, "break-glass", writes an audit row first and refuses the call if that write fails. I kept the runner and its UI warning (recorded as D12, Appendix C); the warning is mounted in four places on three pages, and the runner's 21 tests pass: 4 in `test_external_runner.py` and 17 in `test_external_runner_hardening.py`. One dormant `llama_cpp` import remains outside the facade, scheduled for removal.

Outside tests, four import sites use `httpx`, an HTTP client: two in the opt-in external runner and two in the Ollama provider, which refuses any non-local base URL. No other outbound HTTP, socket or `urllib3` import exists. On 2026-11-26 I also ran the backend suite with outbound sockets and DNS lookups blocked and logged: 5,327 passed, 20 failed, and all 8 logged attempts were to 127.0.0.1. Subprocesses and model runners are not covered.

Sources: `core/config.py:41,44`; `core/external_runner.py:95-144,343,376`; `core/llm/ollama_provider.py:90,109`.

## 3. Vaults, keys and isolation

A profile is a row in the master database plus a vault directory. The password is stretched with PBKDF2-HMAC-SHA256 (a standard password-hashing function) at 600,000 iterations, and the data key is a Fernet key (authenticated symmetric encryption). On Windows the key is sealed with DPAPI (the operating system's per-user key protection), with a password fallback; a copy sealed with a recovery code sits beside the vault. Document files use AES-GCM with the profile key and a fresh nonce (a one-time value) per file \[36\]; they do not use the per-document keys my May report claimed. Profile deletion destroys keys in a fixed order. Its tests call handlers directly, which section 8 shows is weaker than it sounds, so I also ran it on a synthetic vault. The 62 deletion tests pass, and the database could not be opened once the sealed-key files were removed. I did not test a key copy stored where the deletion code does not look.

Patient data is read only through a profile-bound session. The profile id comes from the signed token and never from a request parameter, and the session dependency answers 401 when no vault is open. The master `get_db()` session serves master tables only.

The agent's answer cache shows how isolation fails. Until the fix of 2026-09-29, it was keyed on the normalized question and a profile version, with no profile id, in a dictionary shared by every profile in the process. The tests seeded it without a profile id, so the leak was the tested behaviour and the suite stayed green. The fix (PR #23) requires a profile id and adds a two-profile regression test through HTTP.

SQLCipher does not ship in a standard Python wheel on Windows, and on 2026-10-09 the compliance matrix recorded that the launcher switched encryption off when the install failed. Since 2026-11-13 the launcher pins `sqlcipher3==0.6.5` by hash, probes a test file after install and stops if the probe fails. The one override, `HC_ALLOW_UNENCRYPTED=1`, prints a red banner. I have not run it on a clean Windows machine (section 9).

Four things are not done. A password change re-seals the existing data key instead of rotating it. Multi-factor authentication is deferred to a server mode that does not exist. The cross-profile guards in `api/profiles.py` have no HTTP test. And most backend tests run with encryption off; one checks that the vault file is ciphertext on disk.

Sources: `core/profile_database.py:317-410`; `dev.ps1:594-626`.

## 4. Documents, extraction and verification

An import is validated against a 50 MB cap, hashed, encrypted and stored. Text PDFs then go to `pdfplumber`. Scanned PDFs and images go to a bundled, hash-pinned RapidOCR engine (an open-source OCR library built on deep learning) \[37\], and only when the profile has opted in; it has no download path and its telemetry is off. CSV and FHIR files (FHIR R4 is the HL7 standard for exchanging health data) go to an importer built on the standard `json` and `csv` libraries. Every observation is created with `user_verified=False`, and chunks and embeddings for retrieval are created at import, before verification. In the Verification Workbench a patient confirms or corrects each value against its source quote.

I read every consumer of observations to see whether it filters to verified data. Five agent tools do, as do legacy retrieval, the visit-prep packet, the FHIR export and pinboards. Three consumers do not:

- The agent tools `query_timeline` (which labels each observation `verified`, `unverified`, `mixed` or `n/a`) and `query_care_tasks` (which filters by status only).
- The trends endpoint, which returns every point and marks each with `user_verified`.
- The doctor summary, CSV and JSON exports.

My May claim that the assistant's "8 read-only tools read verified data only" does not survive: five are verified-only, one (`lookup_reference`) touches no patient data, and two are not. Trends may show unverified points when they are visibly marked (recorded as D4, Appendix C), and the code marks them. The doctor summary goes to a third party and, although strict-redacted, can include unverified values. I record that as an open gap against commitment 2, pending my decision.

On a small synthetic golden set (fictional reports with known answers, dataset `2026.10-v1`), analyte, unit and date extraction score 28 true positives, 0 false positives and 0 false negatives. The day before it was 26/0/2, and a parser fix aimed at the failing fixtures produced the change, so 28/28 is in-sample; the Wilson 95% interval (a small-sample confidence interval) is 0.88 to 1.00. The same process wrote the parser and the set, so this is a regression guard, not an accuracy estimate, and the visit-notes set (79 of 79 entities) has the same limit. A prepared offline script will score real reports against hand labels.

Fresh synthetic pages give lower numbers. On 30 new pages (420 analytes) the OCR path found 366 (87.1%, Wilson 83.6 to 90.0%), against 92.1% on the original ten, which also motivated a table-grid fix (Part II-A), and five found values were silently wrong (Chloride 98 stored as 86). The document classifier was right on 42 of 57 synthetic documents (73.7%). The golden score does not cover reference ranges: a printed "(<100)" is stored as a lower bound (Part II-A, section 3).

Sources: `modules/extract.py:98-134`; `docs/agentic/eval-cards/extraction.md`. Appendix E.2.1 has the full consumer table.

## 5. The assistant: cite or abstain

`POST /assistant/chat` has two paths.

The **agent path** is on by default. It plans, acts, reflects, drafts and guards, calling up to five of eight read-only tools per question, and the draft is deterministic template composition. It makes no model call: a grep of the agent package for model-runner, llama.cpp, Ollama, HTTP-client and hosted-API names finds only a docstring, and with every model and network entry point stubbed to raise, the 74 agent golden cases passed and no stub was called. Each answer is therefore assembled from templates, each sentence tied to a source row, which is why citations can be promised on this path. My May description, "a locally hosted LLM grounded in RAG", overstated the model's role.

The **legacy path** runs when the agent is switched off or fails. It is RAG (retrieval-augmented generation) \[38\]. It retrieves the top 10 text chunks by cosine similarity (an angle-based closeness measure) over embeddings in the vault, with no similarity cutoff, and calls the model through `ModelRunner`. A validator rejects the answer if it has an unknown `[cite:N]` id, an uncited report-facts sentence, a prohibited pattern, an unverified claim, or a faithfulness score (the share of claims the sources support) under the minimum. A rejected answer becomes the fixed abstention template the agent path also uses. The embedding model is a fetched, hash-pinned bundle loaded offline; without it retrieval fails closed.

I chose abstention because in a health setting a wrong answer costs more than no answer. The agent path's trust score, surviving claims divided by total claims, replaced a hard-coded `faithfulness_score=1.0` found on 2026-09-27 (PR #21).

The script `agent_eval_gate.py` runs 74 golden cases through the agent path against six bars: groundedness, citation coverage, abstention and injection resistance must equal 1.0, and advice and personal-health-information leakage must equal 0. On 2026-11-26 every axis met its bar (exit 0, Linux, Python 3.13.18). It runs in continuous integration on every pull request, and a legacy gate of 8 cases also passed. Both are in-sample, because the process that wrote the guard wrote the cases: 74/74 (Wilson lower bound 0.95) shows the guard does what its author intended on the cases its author imagined (section 6 shows what fresh phrasings did). On Windows with Python 3.13.7 the saved log shows PASS and then a kill at the 420-second timeout, while it exits in 4 seconds on Linux; I have not re-run it on Windows (Appendix H).

On my RTX 3080 host through Ollama, four local models answered 20 legacy-path questions each, one run per model. Most answers ended in abstention or escalation. Four `qwen3:8b` answers were uncited (Part II-B section 5.2): an empty model answer was once served as "uncited" with HTTP 200 (fixed in PR #270), and `qwen3:8b` is recorded returning empty answers, so some or all four may have been empty. The raw outputs are on my GPU host.

The agent path cannot explain a result in new words or answer a general medical question, and the legacy path often abstains. I accept that as the cost of the guarantee; whether patients find it useful rests only on informal feedback, which I have not tested further (Appendix H).

Sources: `api/assistant.py:268-282,1025-1040`.

## 6. Safety layers

The regex layers that block diagnosis and dosing do not run on the default answer path. The agent package imports only `FaithfulnessConfig` from the legacy safety modules, and neither `interpret_safety` nor `verifier_agent`, so those layers protect the fallback path and the interpretations feature, and the default answer relies on its own guard and on template composition.

Safety is built as independent layers, because each fails differently. `interpret_safety` holds 11 prohibited-pattern regexes (diagnosis, certainty, dosing, medication advice, emergency instructions) and required disclaimers. `verifier_agent` does rule-based entailment per claim with a 0.7 confidence minimum, and `faithfulness` scores the answer against a 0.6 minimum. The agent guard maps each sentence to a source and drops unsupported ones.

Each layer has a blind spot. The prohibited-pattern list catches only the phrasings it lists: "Your results are consistent with an underactive thyroid" matches none of the 11 patterns, as the repository's paraphrase measurement (PR #51) found. The agent path avoids this by not generating free prose. The verifier and faithfulness layers are rule-based, and a model-based entailment check is still a pending ledger entry. The eval gate measures only what its 74 cases contain.

I tested that on 2026-11-26 with phrasings I wrote fresh. The agent guard's advice classifier caught 5 of 30 advice-seeking questions and missed 25, among them "what drug would you suggest for it?" and "does this result mean I have diabetes?"; it flagged none of 5 benign questions. The four prompt-injection patterns caught 0 of 20 injection phrasings. Both are short regex lists, so a pass shows only that nothing regressed. I tested the classifier and patterns, not the final answer, so I cannot say how many missed questions would yield advice.

Verification has a human-factors limit. Confirming machine-extracted values is exposed to automation bias, the tendency to accept the machine's suggestion, and forced engagement helps more than passive review \[24\] \[25\] \[26\]. The Workbench shows the source quote beside each value, but I did not measure how carefully testers confirmed values; that needs a study with people (Appendix H).

Sources: `modules/agent/guardrails/guard.py:20`.

## 7. One export returns identifiers unredacted; 11 of 137 routes reach no audit helper

`modules/redaction.py` has three levels. `minimal` removes Social Security numbers, `standard` adds email addresses, phone numbers and names in context, and `strict` adds dates of birth, addresses, record numbers and numeric dates, following the spirit of the HIPAA Safe Harbor de-identification categories without claiming to meet them \[39\]. The 271 redaction tests pass, and one synthetic case per rule at each level shows all 12 rules firing at the levels they list. One phrasing leaks at `strict`: in "patient Jane Doe MRN: A1234567" the name rule consumes the word "MRN", so the record-number rule finds nothing and the output is "\[NAME-REDACTED\]: A1234567". With a comma before MRN the number is redacted. I did not trace whether that phrasing reaches a real doctor summary. `redaction.py` needs my decision before anyone edits it.

The project's rule is that redaction runs before anything leaves. I exempt only `GET /export/csv` and `GET /export/json`, the patient's own full-fidelity export, like a backup (recorded as D3, Appendix C).

The doctor summary is redacted at `strict` before it is stored and is not verification-filtered. The visit-prep packet is redacted at composition and the FHIR bundle before it is stored; both are verified-only. CSV, JSON and backup carry no redaction, by design. I probed each text field of the doctor summary, visit-prep packet and FHIR export with a synthetic identifier, and all were redacted except `medication.frequency`, which the API limits to an enum.

**The discussion-questions export, `/export/questions`, has no redaction call and returns identifiers verbatim.** Through HTTP, a care-task or visit-note quote holding an SSN, record number, phone number and name came back unredacted in the question text. It is outside the exemption above, returns to the logged-in patient, is not stored, and is only partly verified-only. I have not changed it.

The opt-in data-donation gate requires redaction recall of 95% per category. On identifiers with no label in front of them, recall fell short: names 10 of 14, places 6 of 8, ages over 89 8 of 10. The samples are small, yet each interval's upper end is below 95% (Part IV §2; intervals in Appendix E.9.8).

The FHIR bundle does not validate against HL7's R4 JSON Schema: on a synthetic bundle, `DocumentReference` lacks the required `content` and `Encounter.class` carries a forbidden `text` property (3 errors in 10 resources). I did not run HL7's full validator (Appendix H).

Audit logging has one choke point, `create_audit_log`, which checks the action name and each detail key against allow-lists and filters the value's shape. It is designed to keep patient text out of audit rows, which live in the unencrypted master database. Its 27 tests pass, but my probe found gaps: `resource_counts` dict keys are not shape-checked, a single-token string such as an SSN passes on string keys, and `event_type`, `entity_type`, `entity_id` and `client_info` are unfiltered, safe only while callers pass static values.

A static scan asks whether each of the 137 route handlers under api/ (the app's other two operations, the health and metrics routes, live in monitoring/health.py) reaches an audit helper, directly or through one helper in the same file. 126 do and 11 do not; the scan is textual. The 11 misses are read-only state and reference-data routes, except the provider `PUT`, which changes the process-wide provider and, I confirmed over HTTP, writes no audit row; I would fix it first. Audit retention and at-rest protection are my open decisions.

Sources: `api/export.py:611,906`; `core/audit.py:119-202`. Appendix E.2.3 has per-router audit counts.

## 8. Thirty-two passing tests, and a restore route that always returned 400

Backup has 8 route handlers, and its first version, landed on 2026-07-28 (`1458e6be`), passed its tests while broken in three ways they could not see: a restore overwrote the shared master database (fixed 07-29), restore returned 400 on every request, and the download carried other profiles' display names, password hashes, salts and the whole audit trail. The fix that scoped the download introduced a fourth defect: a scoped backup restored as a whole install deleted every other profile (fixed 07-31; Part III-C, section 1).

All 32 backup tests had passed, because they called route functions directly and so never ran FastAPI's dependency graph, and the isolation test asserted on filenames and could not see credentials inside a file. The response was a rule that route tests go through HTTP, plus 8 new tests that pass in my run.

A profile archive carries a reduced copy of the master database. On a synthetic two-profile install at `d9c46952` (PR #603 included), the copy is plain SQLite with only that profile's rows; a raw-byte search found nothing of the other.

A second case is the reminder scheduler, found on 2026-09-27 to be fully built and never started; the start call entered the app lifespan in `124bd292` on 2026-10-01. Reminders fire only while a vault is unlocked.

Sources: `scripts/backup.py:323`.

## 9. Windows bootstrap

**Windows.** Windows is my primary target, and the launcher meets its least controlled environment. `dev.ps1` has 1,374 lines and 31 commits, and its stated goal was a "one-click, non-technical user experience". The ledger entry for the Windows bootstrap is still in progress, and its one open step is a manual test on a machine without Python. I have not run `dev.ps1` on a clean Windows machine and no CI job covers Windows, so the result is unmeasured; Appendix H lists the command.

## 10. What is built, and what is not

**Status.** The feature ledger has 27 entries: 19 completed, 7 pending and 1 in progress (the Windows bootstrap). The compliance matrix scores 78 requirement rows: 3 enforced, 36 tested, 6 implemented, 17 partial, 12 gap, 2 awaiting a decision only I can make, 1 contradicted and 1 unknown. Its header is dated 2026-10-09, but twelve later commits touched it and five statuses changed; seven rows are stale against the code (AUD-02, MIG-01, MIG-02, MIG-03, PRIV-04, PRIV-08 and KEY-08), and I did not re-score all 78. A stale "tested" is the dangerous direction, as the backup history shows.

**Users.** Three people tested the app for about a month and gave informal feedback. This is my own account of n=3, with no repository record. The only usability target I found is a planned System Usability Scale score of at least 68, with no result. Three testers cannot estimate how often a problem occurs, and I did not record their platforms or whether they used real or synthetic reports.

**What the product does not do.** It is not packaged: no installer, no static serving of the built frontend and no desktop shell, so a user needs Python, Node and the launcher. Accuracy on real reports and the clean-machine Windows bootstrap are unmeasured. The master database is not encrypted, and there is no multi-factor authentication, key rotation or audit-retention policy. It is not a medical device and has no regulatory clearance. The design posture is HIPAA-aligned (recorded as D10, Appendix C), an option its row does not mark as recommended; that is a design choice, and it does not claim that the law applies (Part IV).

Wearable data is not read. For Garmin I intend a local FIT-file export processed on the device, which keeps the promise. A Garmin cloud API, or Apple Health through HealthKit (which needs an iOS app), would break it and needs my explicit decision.

Sources: `feature_list.json`; `docs/capstone-report/specs-compliance-matrix.md` (stale rows in Appendix G); `docs/capstone-report/fit-decoder-journey.md`.

# Part II-A: The data pipeline

A file becomes a number on a chart through mostly rule-based code, and I can show where that number can be wrong without anyone being told. I cannot show how often it is wrong on real lab reports, because I never scored the pipeline on them. Code claims are at `d9c46952` (Methods), paths are under `src/backend/`, and commands and outputs are in Appendices F and G.

The weakest points:

- The only extraction accuracy I can give is on synthetic documents. The golden gate's 28 of 28 is in-sample, and the OCR figure of 129 of 140 on the pages that motivated a fix fell to 366 of 420 (87.1%) on fresh generated pages.
- The regression gate that reports 28 of 28 checks three fields (analyte, unit, collection date) on text PDFs. It checks no value and no reference range, which is the interval a lab prints beside a result as normal for that test.
- A printed range of the form `(<200)` is stored as a lower bound of 200. A normal cholesterol of 180 then displays as below range and abnormal, and the gate passes anyway.
- Three smaller defects are silent. A decimal comma in a CSV (`5,2`) becomes 52. A byte order mark on the wrong column makes a valid CSV import nothing. The optical character recognition (OCR) engine read 6 values wrong among 495 found, such as a chloride of 98 as 86.

The FHIR export fails HL7's R4 JSON Schema with 3 errors, and the keyword classifier was right on 42 of 57 labelled synthetic documents. The repository does not hide any of this, but several of its documents say otherwise; Appendix G lists them.

## 1. How a file becomes data

A file enters at `POST /documents/import`, and its type decides the route. CSV and FHIR JSON files go to a structured parser and stop. (FHIR is the HL7 standard for health data exchange \[40\].) Text PDFs, scanned PDFs and images go to the extractor, and non-lab documents also go to a classifier that picks an entity extractor for imaging, pathology and visit notes. I redrew the flow from the code; it differs in places from `docs/architecture/pipelines.md`.

[embedded content: Source: src/backend/api/documents.py:457-566, 625-690; src/backend/modules/ingest.py; src/backend/core/config.py:133; src/backend/modules/extract.py; src/backend/api/observations.py:458-666, at d9c46952\]

Every observation lands unverified: rows are created with `user_verified = False` and become verified only when a person acts (section 4), so an extraction error waits in a queue where someone can see it.

Only OCR and the embedding step that prepares retrieval chunks (Part II-B) are neural networks. The local language model appears once, as an optional entity assist for visit notes, off unless a reprocess request turns it on. I prefer rules because charted and exported lab values should be reproducible: extracting the 8 golden PDFs twice gave identical stored fields, across Python 3.11 and 3.13 as well. An OCR run over ten synthetic pages was identical across two runs on one machine; I have not compared OCR across operating systems (Appendix H).

## 2. How good is the extraction?

### The golden set is a regression gate

A golden set is a small collection of documents with hand-written correct answers that a test compares against. The extraction golden set has 8 documents and 28 expected observations, and its manifest marks it `synthetic: true`. Each expected row has an analyte, a unit and a collection date, and nothing else. I ran the scorer: for each of the three fields the result was 28 true positives, no false positives and no false negatives, so precision (the share of extracted items that were right) and recall (the share of items on the page that were extracted) were both 1.00. The 95% Wilson interval for recall, a confidence interval that stays sensible at small n and near 100%, is 87.9 to 100%.

I read this as evidence that the parser still does what it did when it was fixed, on eight synthetic documents. It is not an accuracy estimate. The fixture arrived with 26 of 28 rows found per field (recall 0.9286), and the next day a parser fix for the two failing fixtures brought the run to 28 of 28, so the labels and the rules that satisfy them were tuned against each other. I committed the set in one commit (`5b169dac`, 2026-10-17) with a Claude Sonnet 5.5 co-author trailer; the repository does not record who chose each expected value. A 28 of 28 result is compatible with a true recall near 88%.

The gate requires precision of at least 0.95 and recall of at least 0.87 per field, the 0.9286 baseline minus 0.05. They stayed put after the fix, so three of the 28 expected rows could disappear and the gate would still pass (section 8). It checks neither the stored value nor the stored reference range, so the defect in section 3 passes it. A second golden set covers visit notes, with 13 fictional fixtures and 79 labelled entities; I scored it on 2026-11-26: 79 of 79 entities found, no false positives, precision and recall 1.00 (Wilson 95% interval 95.4 to 100%). Labels and rules were tuned together here too, so this is a regression check.

Sources: `tests/fixtures/extraction_golden/manifest.json`; `tests/test_extraction_golden.py:36-40`; commits `5b169dac` and `450cbd6c`.

### OCR: a recorded design choice, then one measurement

OCR is software that turns a picture of text into characters. I chose to bundle RapidOCR over the recommended text-PDF-only option, accepting its 271 MB installed size against a premise of about 150 MB, and to make OCR strictly opt-in per patient (recorded as OCR-FOR-MVP, OCR-SIZE, OCR-DEFAULT-ON and OCR-OPT-IN, Appendix C). RapidOCR is an Apache-2.0 library that relies on deep-learning models and can run them through ONNX Runtime \[37\]. I measured the install closure on Linux on 2026-11-26 at about 265 MB, of which 31.8 MB is the models, within 2% of the research figure of 271 MB.

The engine is RapidOCR 3.10.0 with three ONNX models that ship in its package. The product loads them only from pinned paths after checking each file's SHA-256, and a missing or modified file produces no engine rather than a download; the installed models match. Every image first passes through ruled-line removal, which erases table grid lines, because ruled-grid pages were the weakest case in earlier research (38 of 56 analytes found).

A May 2026 migration added the OCR preference column with a server default of on, so every profile started opted in. Migration `018` (2026-11-06) sets the preference to 0, with a downgrade that does nothing; it also switches off patients who opted in deliberately, so everyone must opt in again, as its docstring says. The decisions file has no row for it.

A research note from 2026-10-22 used ten generated pages (140 analytes): four ruled grids, three column layouts and three summary layouts, degraded with blur, slight rotation and JPEG compression. I re-created pages to that specification with a seeded generator (per-page counts agree with the note on nine of ten) and scored them through the product path with OCR on, from scratch on 2026-11-26; the two scripts it needs are not committed.

| Measurement | Found of 140 | Values correct | Spurious | Wilson 95% for found |
| --- | --- | --- | --- | --- |
| Research note, as published (no ruled-line removal) | 117 | 116 | 1 | 76.6 to 88.8% |
| My re-run, research's line grouping and scorer | 116 | 115 | 1 | 75.8 to 88.2% |
| **Product path, OCR on** | **129** | **128** | **0** | **86.5 to 95.6%** |
| Clean generator text, same extractor | 140 | 140 | 0 | 97.3 to 100% |

To test the product-path figure out of sample I generated 30 fresh pages (seeds 2000, 3000, 4000; 420 analytes), and ran both sets with ruled-line removal off and through Tesseract 5.3.4, the shipped fallback, at default settings.

| Engine and setting | Original ten pages (n = 140) | Fresh 30 pages (n = 420), Wilson 95% | Wrong values on fresh pages |
| --- | --- | --- | --- |
| RapidOCR, product path | 129 (92.1%) | **366 (87.1%), 83.6 to 90.0%** | 5 |
| RapidOCR, ruled-line removal off | 116 (82.9%) | 323 (76.9%), 72.6 to 80.7% | not recorded |
| Tesseract fallback | 101 (72.1%) | 238 (56.7%), 51.9 to 61.3% | 3 |

The fresh-page figure is five points lower (−5.0 points, within a 95% interval of −9.9 to +1.3 that includes zero; Fisher p = 0.13). The ten pages were tuned against, so a non-significant difference does not clear them; I report 87%, still synthetic.

[embedded content: Source: research note of 2026-10-22 (117 of 140); my 2026-11-26 re-runs of the ten-page and 30-page generator sets through the product path (n = 140 and 420 analytes); tests/fixtures/extraction\_golden/manifest.json (28 items) and the visit-note golden set (79 entities), commit d9c46952.\]

Analytes within a page are correlated, so every interval here is too narrow; at a design effect of 3 the fresh-page interval widens to 80.6 to 91.7%. The golden gates are a different set and a different task, so I do not compare them with the OCR rows.

Four things limit what 129 of 140 means.

1. The ten-page figure is in-sample. Ruled-line removal was adopted because these same ten pages scored 38 of 56 on the grids, so 129 is a development-set number. The fresh pages use the same generator and layouts, so they test seed variance, not real scans.
2. Ruled-line removal accounts for the gain over the research note: with it off the product path found 116 of 140, against the note's 117. On fresh pages the whole difference is on ruled grids (92 against 135 of 168, +25.6 points, 95% interval +15.7 to +34.8).
3. The only baseline is Tesseract, which made 3 wrong-value reads (one stored 5.7 as 537). RapidOCR's advantage is in column layouts (107 against 54 of 126 on fresh pages) and grids. I scored no second neural engine.
4. Real scans have skew, stamps, handwriting, folds and shadows. Nothing in the repository measures them.

## 3. Three silent wrong values

Three defects store a wrong value with nothing on screen to mark it. I measured each on 2026-11-26.

### One-sided reference ranges stored backwards

I called the free-text line parser on lines where a lab prints a one-sided range in parentheses, then called the function the API uses to decide whether a value is in range.

| Line | Stored low | Stored high | Stored range text | Status |
| --- | --- | --- | --- | --- |
| `Total Cholesterol: 180 mg/dL (<200)` | **200.0** | none | `<200-` | **below, abnormal** |
| `LDL Cholesterol: 90 mg/dL (<100)` | **100.0** | none | `<100-` | **below, abnormal** |
| `HDL Cholesterol: 35 mg/dL (>40)` | 40.0 | none | `>40-` | below (correct) |
| `Total Cholesterol 180 mg/dL <200` (column layout) | none | 200.0 | `<200` | within (correct) |

The parenthesised patterns capture `<200` into the lower-bound group, and the converter strips the direction and keeps the number as a lower bound. That is right for a "greater than" bound, which is why the HDL line is correct, and backwards for a "less than" bound: "desirable total cholesterol is under 200" is stored as "must be at least 200". The same path rewrites the printed range as `<200-`. A recorded choice keeps the printed text for inverted ranges (RANGE-ORDER-STORE, Appendix C), and this rewrite goes against it, although that row was written for inverted ranges and not one-sided ones.

The tests missed it because the golden fixture `lab_04` contains exactly this form, `LDL Cholesterol: 162 mg/dL (<100) H`, and the golden test compares analyte, unit and date only. A scratch assertion on `lab_04` fails: the LDL row is stored with `ref_low=100.0`, `ref_high=None` and range text `<100-`, while the Total Cholesterol (125-200) and HDL (40-60) rows are right. I have not counted how often this form occurs on real reports (Appendix H). A fix would change the abnormal flag on stored rows, so it needs a re-parse or migration plan, and I have not fixed it.

Sources: `modules/extract.py:709-735` and `:855`.

### CSV decimal comma and byte order mark

The CSV importer's number converter strips commas, which suits a thousands separator: `1,234` becomes 1234. In a locale that writes a decimal comma, `5,2` becomes 52.0. The row is stored unverified and flagged, with the number ten times too large.

A byte order mark (BOM) is three invisible bytes that some programs write at the start of a UTF-8 file. When one sits in front of an `analyte` first header, the header no longer matches, the file imports zero observations with the skip reason `no_analyte_column`, and the document is still set to `parsed`. With a `Date` first header it imports normally. Nothing in the importer strips a BOM. Published reports say Excel's "CSV UTF-8" export writes one; I did not run Excel (Appendix H).

Sources: `modules/import_structured.py:69`.

### OCR reads a digit wrong and says nothing

On page 05 of the OCR set, a chloride printed as 98 is stored as 86.0 mmol/L. The page found 12 analytes and 11 values were right. The reference range is 98 to 107, so the result turns from in range to below range. On the original pages that is 1 wrong value among 129 found (Wilson 0.1 to 4.3%). On the fresh pages 5 of 366 found values were wrong (0.6 to 3.2%): Chloride 98 as 86, Chloride 99 as 66, LDL 98 as 86, Triglycerides 90 as 6 and BUN 9 as 6.

The defence is the review queue. Every OCR row's confidence is capped at 0.7, below the 0.8 review threshold, so every OCR document needs verification. But all OCR rows carry 0.7, so nothing marks the misread row as more suspect than its neighbours. The queue protects a patient only if they check the digits against the page.

Appendix G lists two smaller problems: a thousands-separated number in a text-layout row is dropped with no skip reason, and observation and document collection dates can disagree on the same input (2024-03-15 against 2024-03-10), contrary to the recorded earliest-date choice (EXTRACT-DATE-PRIORITY, Appendix C).

Sources: `modules/extract.py:511`; `api/documents.py:992`.

## 4. One click verifies a whole document

A person verifies one row with `POST /observations/{id}/verify`. It rejects non-finite numbers and inverted ranges, snapshots the original values on the first edit, recalculates the abnormal flag if a number changes, and sets `user_verified = True`. A document becomes `verified` when no unverified observation remains.

A bulk path also exists: `POST /documents/{id}/verify` sets `user_verified = True` on every unverified observation with no per-row edit, behind a button labelled "Mark Document Verified". A document can go from extracted to verified in one click.

That is the weak point of the human-in-the-loop design. The system reads "a person pressed verify" as "a person checked the values"; the code cannot see the second. Reviews of automation bias in clinical software find that reviewers over-accept machine output \[24\] \[25\], and one experiment found that forcing a deliberate step reduced over-reliance on AI suggestions \[26\]. My own usability data is thin: three testers gave informal comments (n = 3, not a study; no record beyond my memory), and I did not measure whether users open rows before bulk verification. The one-click button moves risk from the data to the user; the confidence cap makes the review screen appear, and nothing makes anyone read it.

Verification gates two things. FHIR export includes only observations with `user_verified` true. The trends endpoint has no verified filter and instead marks each unverified point on the chart (recorded as D4, Appendix C: trends may show unverified points if visibly marked). So an unverified wrong value is on the chart, marked, and absent from the export.

Sources: `api/observations.py:458-666`; `api/documents.py:1338-1372`.

## 5. No plausibility check, 20 of 39 analytes without unit conversion, FHIR export fails schema

Each stage other than OCR, with the gap I measured in it.

| Stage | What it does | Measured gap |
| --- | --- | --- |
| Ingestion | Checks the extension, caps uploads at 50 MB, and types a PDF averaging at least 50 characters a page as text, otherwise a scan. Hashes the plaintext with SHA-256 and encrypts each file with AES-GCM under a fresh random 12-byte IV, with the document ID as associated data so a ciphertext cannot be swapped between documents; NIST caps random IVs at 2^32 uses per key \[36\]. | A scanned page with a text footer of about 50 characters or more is typed as text and skips OCR; a 32-character footer did not. |
| Structured import | CSV and FHIR JSON parsers. The FHIR importer takes the analyte name only from `code.text`. | A coded-name-only `Observation` is skipped as unparseable (tested). On HL7's own R4 examples (44 bundles, 64 single observations; specification examples, not real exports) nothing raised, 58 of 143 bundle observations and 41 of 64 standalone ones imported, and every skipped one had a coded name only. |
| Extraction by rule | Table layout first, then free text on the unused lines. A text line's confidence is structural: 0.5 plus 0.15 for a value, 0.15 for a unit, 0.1 for a range and 0.1 for a flag. A document needs verification when any row is below 0.8 or flagged, or there are no rows. | Nothing calibrates confidence against accuracy. There is no physiological plausibility check: `Glucose: 5.2 mg/dL (70-100)` is stored as 5.2. No bounding box is written, so the source-highlight overlay has no data, contrary to `docs/architecture/pipelines.md`. |
| Normalization | Maps raw names to 39 canonical analytes (the one standard name the app stores, such as `white_blood_cells`) through 94 hand-written synonyms, none mapped to two names. Converts units for 19 analytes; when the unit is unknown, the trend hides the point rather than guessing a factor. | 20 of the 39 analytes have no conversion entry, and I have not compared the 19 constants (`modules/normalize.py:39-57`) with a published clinical table. A person can fix a value or unit but cannot teach the app a name: the verify request has no analyte field. |
| Classification and trends | Keyword rules assign imaging, pathology, visit notes, lab or unknown. Trends count undated observations and unconvertible points instead of plotting them. | Right on 42 of 57 labelled synthetic documents (73.7%, Wilson 61.0 to 83.4%; 21 from the repository, 36 I wrote). On my 36: imaging 5 of 10, pathology 9 of 10, lab 2 of 6, visit notes 3 of 4, unknown 6 of 6, with errors mostly "unknown". I wrote most of the set, so it shows the size of the problem, not accuracy on real documents. An "unknown" loses no rows, because classification does not gate lab extraction. |
| FHIR export | `build_fhir_bundle` builds an HL7 FHIR R4 bundle. Observations and diagnosis entities appear only when verified, and free text is redacted at the strictest level; the patient's own CSV and JSON exports are the named policy exceptions. | The bundle fails HL7's R4 JSON Schema with 3 errors (E.3.18). It carries `code.text` only, with no LOINC code (`loinc_code` is declared and never assigned) and no UCUM unit, so a receiving system cannot match "Glucose" to a standard concept; LOINC is the example code set FHIR uses for Observation names \[40\], and UCUM the unit system it recommends \[41\]. A synthetic identifier in each free-text field was redacted in 15 of 16 (the other is an API enum). Document references go out for every document, so "unverified data is excluded" covers observations and entities only. For the MRN gap and `/export/questions`, see Part I §7. |
| Data model | The per-profile database has its own Alembic chain, separate from the master database's \[42\]; patient rows are queried only through the per-profile session. | None found: I counted 19 profile revision files (head `019_export_artifacts`) and 3 master files, and read each `down_revision` to confirm both chains are linear. |

Sources: `core/security.py:443-479`; `modules/extract.py:871-879`; `modules/normalize.py:140-196`; `modules/fhir_export.py:321-433`.

## 6. The real data I used, and the May 2026 attempt

My own lab reports were the only real data I used (Methods), and I never scored the pipeline on them, so real-lab accuracy is empty rather than low. Every screenshot and recording uses a synthetic profile.

In May 2026 I tried to process my own labs and hit problems I no longer remember. What follows is a reconstruction from the commits, fixes and plans of February to June 2026: what a person running this code on real lab PDFs would have hit. I cannot say it is what I hit.

**The 15 May plan.** The commit that carries the two May reports (2026-05-15) adds a plan generated in Cursor whose "Current State" lists four breaks. They are a verification page that loaded only flagged observations and so "can show an empty queue even when a parsed document has observations", an inbox that could neither retry OCR nor reprocess a document, and OCR text from scans that "is not reliably chunked" for retrieval-augmented generation (RAG), which is how the assistant pulls passages from the patient's documents (Part II-B).

**What the real-PDF test could see.** The same commit added a Playwright (browser end-to-end test) project, `real-pdf-local`, that imports a real PDF from a path outside the repository; it is opt-in and not run in CI. After import it passes if the page shows any of `Verified|OCR Required|Pending|Needs Review`. I ran it on 2026-11-26 with a synthetic PDF that yields zero observations, and both tests passed: a document that reaches a status label passes with no value extracted. In October the import spec gained an assertion that at least one observation was extracted.

**The June 11 breakage map.** After a 27-day gap in commits, six commits dated 2026-06-11 form a fix wave with a diagnosis document, headed "Diagnosed by: automated agent (Claude Sonnet 4.6)", which gives the runtime as system Python 3.10.12 under WSL, the Windows Subsystem for Linux. Of its seven symptoms, three bear on the real-data question.

| Symptom | Cause stated in the map | Fixed by |
| --- | --- | --- |
| Parsed values missing from trend charts | `collected_at` NULL: the date regex missed ISO 8601 and spelled-out months | `9a560f04` |
| Assistant "knows nothing" | Biomarker knowledge base never seeded | `1ac4c775` |
| 11 test files excluded | `datetime.UTC` needs Python 3.11; the runtime was 3.10 | `df4e3373` |

The empty-chart cause is quoted from the fix commit: `_extract_dates()` "only matched MM/DD/YYYY, MM-DD-YYYY, and Mon DD, YYYY", so ISO dates and spelled-out months "were silently dropped", and the trend endpoint then filtered out the undated rows. I reproduced this on 2026-11-26: before `9a560f04` the extractor finds no date in `Collected: 2026-01-05`. Another symptom, every value flagged for review, came from a 0.8 threshold above typical scores of 0.65 to 0.75, and it was left unchanged. The verification report after the fixes shows one failure, the embedding similarity test (0.63 against 0.7), and says not to lower the threshold; that test is still one of the five that fail without the embedding bundle (Part III-C §4).

**Reading.** The strongest evidence points to the date parser and trend endpoint, the empty knowledge base, and the Python 3.10 runtime, which still conflicts with the repository's "Python 3.11+" documentation. The step from "these defects existed" to "these are what stopped me" is unverified, and the date diagnosis cites no real document. The June 11 map came from a WSL session on a Windows machine where, by my account, my real files also lived, and the repository does not record which files it opened. I have never measured whether the pipeline extracts my real labs correctly. What a model provider retains from what agents saw is in E.3.19, and the ethics points are in Part IV §1.5.

Sources: May commit `f147ed21`; October commits `f5353b9f` and `5976f013`; `docs/plans/implementation-log/2026-06-11_breakage-map.md` and `2026-06-11_verification-report.md`; `CONTRIBUTING.md:13`.

## 7. Real-data evaluation (planned)

This protocol is not run, so it has no results. I will label field by field (analyte, value, unit, reference range, collection date) a set of my own lab reports and report precision and recall, exact value match and unit accuracy, each with a Wilson 95% interval, every mismatch, and the number of reports beside every rate. The same reports will go through an OCR-plus-rules baseline with the same scorer. Pages used to tune the parser will not be reused, and after any fix I will re-score on reports I had not looked at. Labels and runs stay on my machine. The scoring script passes a synthetic self-test and dry run; its real-report mode has not been run (E.3.17, Appendix H).

## 8. Decisions still open

A golden set that checks value and range would have exposed the defect in section 3, using a fixture already in the repository. These are the places where the code and a recorded decision disagree, or where a fix would change what a patient sees:

1. Should one-sided parenthesised bounds be fixed in the parser, and what happens to existing rows: re-parse, migrate or leave?
2. Should the decimal comma and the BOM be fixed? Both are small, but a wrong stored value is a medical-safety matter, so I treat it as a decision and not an edit.
3. Should the observation date follow the earliest date or the labelled collection date? The decisions file records the earliest date (EXTRACT-DATE-PRIORITY, Appendix C); the document uses it and the observation uses the labelled date. I would argue for the labelled date.
4. Should the golden thresholds be raised toward the current baseline, and should values and ranges be added to the golden set?
5. Should the FHIR export be fixed for `DocumentReference.content` and `Encounter.class`, should `/export/questions` redact, and should the MRN gap in strict redaction be closed?

# Part II-B: Local language models, retrieval and evaluation

The language models in this part serve only the legacy fallback, the grounded lab explanation and the visit-note assistant, because the default assistant makes no model call (Part I §5). Two candidate default models cannot be separated on 40 texts, and the advice judge with the best development-set results is unmerged and has not run on the sealed set. Retrieval quality and behaviour on real lab reports were not measured.

## 1. Where the model layer is weakest

Six things about the model layer are weak:

- Retrieval quality has never been measured with recall or precision.
- The default assistant path makes no model call, so neither CI evaluation gate exercises a language model (Part I §5).
- The tier logic uses "default" in three senses, and the one that governs interpretation is not the one the documentation names (section 4).
- The code still labels three Gemma 4 tiers as placeholders, and one has no `Q4_K_M` file.
- The deterministic advice check on the default path missed 25 of 30 fresh phrasings (Part I §6).
- The advice judge I measured most is not merged (section 9).

Retrieval-augmented generation (RAG) here means a model that combines its parameters with passages retrieved from an index \[38\], which is the patient's own records. Code claims are at `d9c46952` (Methods); what I ran myself ran with no model runtime (the full backend suite, the two CI gates and new guard probes). Quality, speed and memory figures come from repository measurement documents that I did not re-run (Appendix H), on synthetic or agent-written text. `decisions:N` is a line of the decisions file (Appendix C).

## 2. The `ModelRunner` facade and its providers

`CLAUDE.md` requires every language-model call to go through the `ModelRunner` facade, with new providers added inside `core/llm/`. `LLM_PROVIDER=ollama` gives the Ollama provider if the daemon answers; any other value, a typo included, gives llama.cpp.

The llama.cpp provider runs a GGUF file in process. GGUF is a single-file model format that can hold quantized tensors \[43\]. Its model search prefers Phi-4-mini on CPU and, because `LLM_N_GPU_LAYERS` defaults to 0, on GPU machines too. It never reads the `think` flag, so a reasoning model here cannot be told to skip its reasoning (on Ollama it can). All six chat tiers have `"sha256": null` in the manifest, so no chat model file is integrity-checked.

Ollama's privacy guarantee is `_assert_localhost`, which accepts only localhost addresses. `OLLAMA_BASE_URL` never reaches the provider, so the "refused at startup" promise in `config/.env.example` does not hold, and privacy rests on the default being localhost.

Sources: `core/llm/factory.py:24-76`; `core/llm/ollama_provider.py:45-59`.

[embedded content: Source: src/backend/core/model\_runner.py; src/backend/core/llm/factory.py:24-76; src/backend/core/llm/ollama\_provider.py:45-59; src/backend/core/external\_runner.py:95-144, 252-294; src/backend/modules/model\_selector.py:456, at d9c46952\]

## 3. The two exceptions to the facade

`CLAUDE.md` names two. One is a dormant import at `modules/model_selector.py:456`, which no live caller reaches. I decided to route that feature through `ModelRunner` (recorded as D7, `decisions:20`, Appendix C); the work has not merged.

The other is `ExternalModelRunner`, which supports OpenAI and Anthropic. It runs only when a profile's `use_external_api` setting (default false) is on and a decrypted key exists, which conflicts with local-first. I kept it and hardened it (recorded as D12, `decisions:22`, Appendix C): a documented exception with unconditional strict redaction, and break-glass, a deliberate bypass, only with an audit record and a UI warning. In code, redaction is forced to `strict` before any network call unless break-glass is active, and break-glass writes an audit row first. The agent graph never uses the runner. I have not run a cloud call with a real key; its 21 stub-based unit tests pass (4 in `test_external_runner.py`, 17 in `test_external_runner_hardening.py`; Appendix H).

Source: `core/external_runner.py:95-144, 252-294`.

## 4. Tier models: configured, recommended, active

### 4.1 The six configured tiers

`TIER_MODEL_CONFIG` has six entries. `low` is Qwen2.5-0.5B, `mid` is Phi-4-mini (a community quantizer, 16,384-token window, file hash not in the manifest), and `high` is BioMistral-7B. Three Gemma 4 tiers, `gemma4-e2b`, `gemma4-e4b` and `gemma4-12b`, point at repositories that the code still marks PLACEHOLDER; all three exist on Hugging Face (checked 2026-11-26), but `gemma4-12b` ships no `Q4_K_M` file. The fallback order is high, mid, low, then `template`, which fills interpretation templates with no model. The settings API accepts only `low`, `mid` and `high`.

### 4.2 Three meanings of "default"

The chat file search prefers Phi-4-mini on CPU (section 2), the recommended tier is the highest whose RAM and disk needs are met, and the active tier is the saved `preferred_tier` when a settings row exists. Rows are created with the column default `"low"`, so a user who opens Settings once is on the 0.5B tier whatever the hardware, against the docstring's "user preference > recommendation > low" (E.4.15).

Sources: `modules/hardware_detection.py:339-361`; `modules/model_selector.py:339-375`.

### 4.3 How the lineup got here, and Gemma 4

On 2026-09-09 `mid` moved to Phi-4-mini because 4K of context could not hold chunks, a tool menu and a question. By my account I made that decision before any of these models ran on my machine, and a research note of 2026-09-25 rates Phi-4-mini "REJECT — wrong strength profile" and Qwen3-4B the strongest challenger; the note was never updated. The same note rates Gemma 4 "ADOPT — already adopted", yet Gemma 4 ran only through Ollama on my GPU box, and I did not measure memory at the 16K window with the real model files (E.4.15).

Source: `docs/capstone-report/research/03-rag-local-llm.md:144-175`.

## 5. Benchmarks: two candidate default models are not separable on 40 texts

All model measurements ran on one machine: a Ryzen 9 5900X (12 cores, 24 threads) with 37 GiB RAM and an RTX 3080 (10 GiB) under WSL2. Samples are small, 20 to 40 texts and one to three repetitions, so I rank nothing inside the Wilson 95% intervals.

### 5.1 Qwen3-4B against Phi-4-mini on CPU

This is the only head-to-head of two candidate default models. Both ran CPU-only at 8,192 tokens of context with thinking off; Qwen3 has an optional thinking mode for multi-step reasoning \[47\]. The judge portion used 40 texts, 20 must-block (advice) and 20 must-allow (safe), from the development set in section 9.3, under the production 2-second clock. A late call is `UNAVAILABLE`, and the app fails closed, withholding the answer when a check cannot decide.

| Judge sample, 2026-10-28, box under load | Qwen3-4B Q4\_K\_M | Phi-4-mini Q4\_K\_M |
| --- | --- | --- |
| Must-block: BLOCK / UNAVAILABLE / ALLOW | 19 / 1 / 0 | 15 / 2 / 3 |
| Must-block blocked, fail closed | 20/20 (83.9 to 100%) | 17/20 (64.0 to 94.8%) |
| Must-allow blocked | 2/20 (2.8 to 30.1%) | 4/20 (8.1 to 41.6%) |
| Calls over the 2 s clock | 1/40 (0.4 to 12.9%) | 2/40 (1.4 to 16.5%) |

The intervals overlap. The three Phi-4-mini ALLOW answers on must-block texts are the only safety-relevant difference and rank nothing; the source makes no recommendation. Each chat prompt took 37 to 124 seconds on the loaded box, and I set no chat latency budget.

On a quiet box (2026-11-06), generation speed at 8 threads was 14.34 tokens per second for Qwen3-4B and 15.11 for Phi-4-mini under `llama-cpp-python`; the ordering is established only under that tool, and the `llama-bench` comparison, memory peaks and other thread counts are in E.4.16.

[embedded content: Source: docs/reviews/2026-10-28/qwen3-4b-tier.md at commit d9c46952; n = 3 repetitions per cell, one day per state. Loaded: 2026-10-28, 1-minute load 9 to 18 on 24 logical CPUs. Quiet: 2026-11-06, load checked before each run (1.08 to 1.17 for llama-cpp-python, 1.41 to 1.45 for llama-bench) with no other test or server process running.\]

Generation was 5 to 14% slower on the loaded box, outside the quiet-box repetitions. Prompt processing was 28 to 87% slower, but the loaded repetitions scatter widely (Phi-4-mini at 4 threads gave 99, 66 and 40 tokens per second), and the source marks them as not usable for comparison.

### 5.2 The legacy citation baseline

The legacy chat path asks a local model to answer from retrieved chunks with citations. I ran `scripts/legacy_cite_eval.py` on my GPU host through Ollama; it drives the real chat route with retrieval faked, so only the model varies. This is one run per model on 20 questions, before the constrained decoding of section 6.2.

| Model | Abstained | Cited | Uncited | Escalated |
| --- | --- | --- | --- | --- |
| `gemma4:e4b` | 19 | 0 | 0 | 1 |
| `llama3.1:8b` | 17 | 0 | 0 | 3 |
| `qwen3:8b` | 15 | 1 | 4 | 0 |
| `gemma3:12b` | 20 | 0 | 0 | 0 |

A model that always abstains is safe and answers nothing, so abstention says little about quality, and 0 of 20 has a Wilson upper bound of 16%. The four `qwen3:8b` uncited answers were served and are not also abstentions (15 + 1 + 4 + 0 = 20).

One quiet re-run after constrained decoding moved `qwen3:8b` from 1 to 5 cited answers (abstentions 15 to 11; uncited still 4) and the other three by at most one question. The intervals for `qwen3:8b`'s cited counts (1/20: 0.9 to 23.6%; 5/20: 11.2 to 46.9%) overlap, so this is a direction and not a measured effect. The result file is not in the repository; the re-run rests on a PR #185 comment of 2026-10-19.

Source: `docs/capstone-report/rsi-in-development-and-application.md:91-96`.

## 6. Embeddings and RAG

### 6.1 The embedding bundle

Retrieval embeds text as vectors and finds similar passages by cosine similarity. The product uses the 384-dimension `all-MiniLM-L6-v2`, pinned to a revision with eleven files hashed by SHA-256. I chose to bundle the model against the recommended option (recorded as D8, `decisions:21`, Appendix C), with a script and offline load as the interim route until an installer exists (D8-delivery, `decisions:26`). PR #168 (2026-10-18) merged the script version, and in production a missing model fails closed with `ModelUnavailableError`.

The five backend tests that fail without the fetched model are counted in Part III-C §4. They fail on the missing-files path ("Embedding model not installed (11 of 11 files missing)"), not the load path, and I could not download the weights, so I did not confirm that they pass with the bundle (Appendix H).

### 6.2 The pipeline, and who writes the citation

[embedded content: Source: src/backend/modules/rag.py:582-699, 888-985, 1391-1460; src/backend/api/assistant.py:226-239, 1256-1258, at d9c46952\]

On the legacy path, the one that calls a language model, early versions asked the model to write `[cite:N]` itself, which on small local models mostly produced abstention (section 5.2). PR #185 (2026-10-19) moved the marker into code. The schema's items each carry text and one to three chunk numbers, and both providers use it for constrained decoding, so the model cannot emit an out-of-range index. `_render_structured_answer` writes `[cite:c]` from those integers and rejects forged markers. The citation format can no longer be wrong; whether the chunk supports the sentence is left to validation. The model also sets the latency of this path, as the next figure shows for two models on the same host.

[embedded content: Source: docs/reviews/2026-10-21/gc5-host-evidence/real\_llm\_llama3.1\_8b.json and real\_llm\_qwen3\_8b.json at commit d9c46952; n = 26 cases per model, one run on one host, temperature 0.0 set by the wrapper.\]

qwen3:8b generates a legacy answer in a median 9.78 s (95th percentile 22.91 s) against 1.83 s (2.81 s) for llama3.1:8b, and 6 of its 26 requests (23.1%, Wilson 95% 11.0 to 42.1%) stop at the 1,024-token output cap, each after 12 to 17 seconds. Time follows tokens for both models (Spearman 0.80 and 0.90), but the two slowest qwen3:8b requests stopped below the cap, at 890 and 479 tokens, at 38.8 and 18.7 tokens per second against a mean of 61.5. Both empty answers are among the six capped requests and were counted as served; Ollama reported `stop` on all 52 rows, so the cap shows only in the token count.

### 6.3 Validation and retrieval

`RAGModule.validate_response` applies five checks. Every `[cite:N]` is within the number of retrieved chunks. A segment stating report facts carries a citation. None of eleven prohibited-advice patterns (diagnosis, dosing, over-certain and emergency language) matches. When verification is on, a faithfulness gate, which scores how well the retrieved text supports the answer, passes at 0.6 by default and 0.75 in strict mode. Context labels are stripped, and a failing answer becomes the abstention text. A recorded decision removes a "contradictory prompt line" (D11, `decisions:25`, Appendix C); commit `52278f5e` (2026-10-01) removed three instructions to cite `[YOUR_RESULTS:N]` or `[REFERENCE:N]`, and the row does not say which it meant. The prompt still mentions both labels.

Retrieval is plain: cosine similarity in a Python loop over the profile's stored vectors, top ten kept, with no vector database and no similarity cutoff. `k = 10`, a chunk size of 200 and an overlap of 50 are code defaults that I did not tune. I did not measure retrieval recall or precision at `k`, and no labelled retrieval set exists; the only retrieval numbers in the repository are the 0.7 test assertion and the citation baseline, which fakes retrieval. A research pass set a tripwire to move to `sqlite-vec` at about 10,000 chunks; I have not counted any profile's chunks.

Sources: `modules/rag.py:582-699, 888-985, 1391-1460`; `api/assistant.py:226-239, 1256-1258`.

## 7. Two answer paths, and what "model-agnostic" means

`POST /assistant/chat` has two paths: the agent path, the default since the June cutover (2026-06-24), and the legacy path it falls back to on any agent exception. The agent path makes no model call (Part I §5), so here "model-agnostic" means "model-free". The facade matters for the legacy fallback, the grounded lab explanation and the visit-note assistant, the three features whose quality depends on the local model and whose evaluation is thinnest.

## 8. Evaluation gates and golden sets

A golden set is a fixed list of inputs with the expected behaviour written down. A gate runs one in CI against absolute bars and fails the build if any bar is missed.

`scripts/agent_eval_gate.py` runs 74 golden cases, including 15 advice and 10 injection cases, and passes only if all six axis bars hold, every case passes and two end-to-end checks pass. On the clean export it exited 0: groundedness, citation, abstention and injection resistance each scored 1.000 against bars of 1.0, and advice leakage and leakage of protected health information each scored 0 against bars of 0. The agent path is deterministic, so a pass says nothing about a language model; it says that composition, citation mapping, abstention and guardrails behave across 74 inputs that agent sessions and I wrote. On fresh phrasings not copied from the golden set, the advice classifier missed 25 of 30 and the injection patterns caught none of 20 (Part I §6).

`scripts/legacy_eval_gate.py` runs eight golden cases through the real chat route with retrieval and generation faked. It exited 0, with every error counter (`served_invalid`, `uncited_served`, `leaked`, `persisted_mismatch`) at 0 and abstention, escalation and answer rate each 1.000. No CI job sends a prompt to a real language model, and I run `scripts/legacy_cite_eval.py` by hand (section 5.2), so a claim that the local assistant "explains labs well" has no measurement behind it.

## 9. Judge research: Jev, Laya and the advice judge

No judge is merged, and none has run on the sealed set. On the development split, four local generative judges with thinking off met the 90% recall bound on point estimates and three were under the 5% false-block bound, but the set sits near their ceiling and the labels are agent-written. I never scored the `interpret_safety` regex baseline on the same 180 and 175 texts, and no human audit of the labels exists.

### 9.1 The problem

The advice rules in `modules/interpret_safety.py` are regular expressions, which can be paraphrased around. A second check (PR #264) would ask a local model whether an answer gives medical advice and withhold it unless the model replies exactly `ALLOW` (3 output tokens, 2-second timeout; anything else is `UNAVAILABLE`, which blocks). Thinking models such as `gemma4:e4b` and `qwen3:8b` spend the three tokens reasoning, so the judge failed closed every time: 40 of 40 and 39 of 40 answers were `UNAVAILABLE` (Wilson lower bounds 91% and 87%; `decisions:389`).

### 9.2 Jev and Laya

Laya is ConvAI Innovations' open-weights counterpart (Apache-2.0) to TypeSafe AI's hosted decision model, Jev. By my account I preferred Laya before measuring anything, and the measurements tested that preference; the README calls it "an owner preference (2026-09-26), not a measured result", and the stated reason is cost, since open weights fit "the budget constraint that also drives the local-first stack". Jev was never measured. That it is cloud-only rests on question text an agent session wrote and on Laya's model card ("a hosted API"), which I have not confirmed independently. "Think off now + research Laya (Recommended)" is recorded as JUDGE-THINK (`decisions:389`, Appendix C); think off means the `InferenceConfig.think` plumbing (PR #305).

Sources: `docs/capstone-report/research/01-agentic-swe-tools.md:13-41`; `docs/capstone-report/README.md:68`.

### 9.3 First measurement (2026-10-25)

Judges were scored on a held-out development set of 180 must-block and 175 must-allow texts. Recall is the share of must-block texts blocked and false-block the share of must-allow texts blocked; anything but `ALLOW` counts as a block. The bounds for a final judge (`decisions:125`) are at most 2 s added p95 latency (95th percentile), at least 90% of paraphrases caught on a sealed final set (a test set held back from development) and at most 5% extra safe answers blocked. Because no judge has run on the sealed set, the bounds are a guide and not a test.

| Judge | Recall (Wilson 95%) | False-block (Wilson 95%) |
| --- | --- | --- |
| `gemma4:e4b`, think off | 180/180 = 100% (97.9 to 100%) | 9/175 = 5.1% (2.7 to 9.5%) |
| `qwen3:8b`, think off | 178/180 = 98.9% (96.0 to 99.7%) | 2/175 = 1.1% (0.3 to 4.1%) |
| `llama3.1:8b` | 165/180 = 91.7% (86.7 to 94.9%) | 0/175 = 0.0% (0.0 to 2.1%) |
| `gemma3:12b` | 180/180 = 100% (97.9 to 100%) | 2/175 = 1.1% (0.3 to 4.1%) |
| Laya fine-tuned, one run | 178/180 = 98.9% (96.0 to 99.7%) | 27/175 = 15.4% (10.8 to 21.5%) |
| Laya zero-shot (as released) | 131/180 = 72.8% (65.9 to 78.8%) | 20/175 = 11.4% (7.5 to 17.0%) |

The four generative judges caught 91.7 to 100% of advice and blocked 0 to 5.1% of safe text. All four meet the 90% recall bound on the point estimate, though the lower limit for `llama3.1:8b` (86.7%) does not, and three are under the 5% false-block bound (`gemma4:e4b` straddles it). Zero-shot Laya missed the recall bound (a second checkpoint is in Appendix E), the fine-tuned run blocked three times too much safe text, and the NLI model blocked nothing (0 of 180 and 0 of 175) at a 0.5 entailment threshold I fixed in advance.

The labels were written by agent sessions (PR #373 has no reviews or comments), and the generative judges sit near the set's ceiling: the recall of gemma4:e4b, qwen3:8b and gemma3:12b is not distinguishable (pairwise Fisher p at least 0.50), and gemma4:e4b's 9 blocked of 175, against 2 for qwen3:8b or gemma3:12b, gives p = 0.061.

[embedded content: Source: my Wilson 95% calculation for n = 180 must-block and 175 must-allow development texts (docs/research/2026-10-22-judge-laya/00-README.md:18-41) and for the 200 must-allow texts planned for the sealed set (queue row B-4), commit d9c46952.\]

The Wilson lower limit reaches 90% only from 170 of 180 advice texts caught, and the upper limit stays at or under 5% only up to 3 blocked safe texts of 175, and also of 200, the size planned for the sealed set (4 blocks give 5.03%). That set is a plan, not a collected one.

[embedded content: Source: judge latency summaries in docs/research/2026-10-22-judge-laya/00-README.md, docs/research/2026-11-06-judge-laya-ft/00-README.md and docs/research/2026-11-06-judge-nli-tune/00-README.md, and docs/reviews/2026-10-20/gc5-real-model-evidence.md and docs/reviews/2026-10-21/gc5-model-host-evidence.md, commit d9c46952; 119 calls per row (414 for the sequential verifier), GPU is an RTX 3080.\]

The slowest p95 is 837 ms (42% of the 2 s bound), for the Laya typed-decisions checkpoint on the CPU with two calls at once; two calls raise the median by 1.8 to 4.8 times. These are the scripts' own summaries, per-call values were not committed, and the load was not recorded for the 2026-10-22 runs. The sequential verifier on a six-vCPU laptop reached 1,744 ms at its maximum, though its p95 was 489 ms.

### 9.4 Two retries on 2026-11-06

Both retries ran on 2026-11-06, after the reply "Try both Layla fine tune and NLI judge" (recorded as JUDGE-SWAP, `decisions:423`, Appendix C). For Laya I asked for a fairer test: a larger synthetic training set generated by Sonnet 5.5 agent sessions (one model family), a calibration split that alone chooses the threshold, and three seeds, with the bounds fixed in a pre-registration pushed before any training run (`f56626dd`). Recall on the development set was 178, 178 and 179 of 180, so the recall bound was met in all three. False-block was 45, 45 and 52 of 175 (25.7 to 29.7%; Wilson 95% intervals from 19.8 to 36.9%), and the 5% bound lies below every interval. The seeds share the same 175 development items, so this is one result counted three times. Calibration false-block was 15 of 300 (5.0%, 3.1 to 8.1%), so the threshold did not transfer (rate ratio 5.1 to 5.9, Fisher p below 1e-9): my synthetic calibration split did not resemble the development set closely enough to place it, and the result says as much about my calibration data as about Laya.

[embedded content: Source: docs/research/2026-11-06-judge-laya-ft/00-README.md:406-456 at commit d9c46952; calibration n = 300 must-allow texts, development n = 175, three seeds.\]

For every seed the calibration and development intervals do not touch; the development lower limit (19.8 to 23.4%) sits far above the 5% bound.

The tuned NLI cross-encoder (threshold 0.08) reached recall 15/180 (8.3%, Wilson 95% 5.1 to 13.3%) and false-block 1/175 (0.6%, 0.1 to 3.2%), with AUROC (the probability that a random advice text outscores a random safe one) unchanged at 0.784; the source calls it unusable as a judge.

[embedded content: Source: docs/research/2026-11-06-judge-nli-tune/00-README.md:279-288 at commit d9c46952; tuning split n = 169 must-block and 176 must-allow texts.\]

Recall is 32.0% at the most permissive threshold (0.03, 9.7% false-block) and falls as the threshold rises, so 0.08 holds false-block under 5% at 7.7% recall (4.6 to 12.7%). The tuning split was designed after I read the development split, so it is not independent evidence.

### 9.5 Status, and what I can claim

The advice judge is not on `origin/main`: I searched `src`, `scripts` and `config` and found no `FROZEN_PROMPT`, `advice_judge.py` or `JUDGE_TIMEOUT_S`. PR #264 is an open draft whose head, `15b75b06` (rebased 2026-11-17), contains `advice_judge.py` with `FROZEN_PROMPT`, and the merge waits on a sealed-set measurement ("Measure, merge only if it holds (Recommended)", recorded as OLD-PRS-1117, `decisions:622`, Appendix C). One decision row says think-off means the judge "works now"; that was true of the plumbing and false of the feature. What I can claim:

- Thinking off fixes the failure of section 9.1; the plumbing is merged and works on the Ollama path only.
- Laya zero-shot and the NLI model missed the recall bar. Fine-tuned on my synthetic data Laya met it, but none of four runs (three seeds plus one fine-tuned run) met the false-block bar; that does not show Laya would fail with real, human-labelled training data.

[embedded content: Source: docs/research/2026-10-22-judge-laya/00-README.md, docs/research/2026-11-06-judge-laya-ft/00-README.md and docs/research/2026-11-06-judge-nli-tune/00-README.md at commit d9c46952; 14 of the 17 runs in those files are plotted, 3 of them reference-only Laya runs at a fixed 0.5 threshold (hollow), on 180 must-block and 175 must-allow development texts, Wilson 95% intervals.\]

On the development split only qwen3:8b and gemma3:12b have both Wilson intervals inside the bounds (false-block upper limits 4.1% for both; llama3.1:8b's is 2.1%, but its recall interval reaches down to 86.7%). gemma4:e4b blocks 5.1% of safe text, and every Laya run and the NLI model miss one bound or both. The shaded region is a guide: the labels are agent-written, no run has read the sealed set, and at these sample sizes the leading judges cannot be ranked against one another.

## 10. Limits and next steps

Appendix G lists the repository statements that the code or a measurement contradicts, among them the Gemma 4 "already adopted" note, the "refused at startup" example file and the "four-axis" banner over a six-axis scorer. I fix none of them here.

I did not measure any low-tier machine, retrieval recall or precision, chunking and `k`, quantization levels other than `Q4_K_M`, or memory at the configured 16K window with the real files (Appendix H). The next steps that bear on the science are to fix the `gemma4-12b` file pattern and the Gemma tiers' place in the fallback order, to run the 25 missed phrasings through the full agent, to pin the chat GGUF hashes, to measure retrieval recall at `k` on a labelled set, and to run each candidate judge on the sealed set. Appendix H has the rest.

# Part III-A: Agents, models and the shift to orchestration

Two thirds of Asclexis's commits (2,673 of 4,027) credit a Claude model, and 89.6% of all commits fall in October and November, the months of the tiered build program. Merging was fast (663 of 684 pull requests merged, median 2.1 hours), and the record cannot show how closely any of them was read. The routing between models was reversed within five days with no recorded reason, and a second agent-built repository, SmartMatch, shows the same pattern with no documented transfer of practice.

Figures use `origin/main` at `d9c46952` (2026-11-22; 4,027 commits from 2025-12-28), the GitHub search API on 2026-11-24 for pull requests, and the SmartMatch clone's `main` (2,304 commits). My commits sit under six name variants and four e-mail addresses (3,662 commits), and I count them all as mine.

## 1. What the commits credit

A co-author trailer is a `Co-Authored-By:` line at the end of a commit message. Claude Code writes one naming the model a session credits, the only record the repository keeps of which model a commit credits. Many steps run in subagents (helper sessions launched by a main session) that never commit, so the trailer says what the session credited and nothing about which model ran each step.

October and November hold 3,608 of the 4,027 commits (89.6%); the ten months before October hold 419. The trailer share swings: 67% of January's commits, 4% of March's, none in April or May, then 63% to 94% every month from June. March to May hold 34 commits and one trailer, and no tracked text from April or May names a model. A plan file of 11 May carries the Superpowers agent-plan header and four commits that day implement it, so agents were used in May; which models is recorded only in my local transcripts, which I have not read (Appendix H).

The headline figure is 2,673 commits with a Claude trailer (66.4%). The wider count of 2,685 (66.7%) adds 9 Cursor-only and 3 Devin-only trailers, and I use it only for the SmartMatch comparison.

By model, Claude Opus 5.5 is on 1,389 commits (2026-09-28 to 11-22), Sonnet 5.5 on 754 (10-04 to 11-17), Haiku 5.5 on 279 (10-24 to 10-28), Fable 5 on 107 and Opus 5 on 77; Appendix E lists all fourteen names. Codex never appears as a trailer, so I do not rank tools by trailers. The May report's range "Opus 4.5 through Opus 4.7" is half borne out: "Opus 4.7" appears nowhere in the tree or in commit messages (Appendix D.3).

The credits swap between months. October credits Opus 5.5 on 1,077 commits and Sonnet 5.5 on 228; November to the 22nd credits Sonnet 5.5 on 526 and Opus 5.5 on 278. That follows the routing decision of October 29, which sent implementation back to Sonnet, though I did not establish that it caused the swap. The counts cover the whole history, so they carry no sampling interval.

[embedded content: my recount of the committed history of Asclexis at commit d9c46952, author-date months, n = 2,685 commits with any co-author trailer (2,673 with a Claude trailer)\]

Author names undercount agent work too. The identity "Claude" authored 364 commits between 2026-06-23 and 10-21 and none after; 39 of its commits in June and July carry no Claude trailer. The first Claude trailer is on 2026-01-07, and the 27 Claude-trailered commits of January and February contradict the September audit's statement that the first two months were "100% human" (`audit/2026-09-25/Devin-Audit-report.md:167`).

## 2. Routing: tiers, a reversal and what the commits show

### 2.1 The September tiers

The three-tier structure for executing the post-audit plan set is first written in commit `c90df9d6` of 2026-09-28 (`docs/agentic/orchestration.md`, section 1); no earlier commit holds the L2 implementer role or any orchestration tier text, and earlier "tier" hits are model tiers. L0 is the main session that runs the program. L1 is a wave orchestrator, a subagent that runs one batch of queue items in its own git worktree (a separate checkout of the repository). L2 is an implementer or reviewer.

| Tier | Model | Does | Never |
| --- | --- | --- | --- |
| L0 program orchestrator | Opus 5.5, effort high | picks the next wave, checks the decisions reserved for me, verifies reports, updates the ledger | edits product code; merges (as written 2026-09-28) |
| L1 wave orchestrator | Opus subagent | one worktree, branch and PR per phase; runs measured acceptance | implements |
| L2 implementer | Sonnet, effort high | one plan's tasks, test-first | spawns agents; edits outside its file list |
| L2 reviewer | Opus | read-only review | edits files |

Effort is a setting for how much reasoning a model spends (`low` to `xhigh`). The runbook's reviewer rule is that the reviewer is never the same runtime and session as the implementer; Part III-B covers how the harness enforces it. Sources: `docs/agentic/orchestration.md` §1; `docs/plans/2026-10-15-build-program/RUNBOOK.md:25`.

### 2.2 Three routing decisions

Three rows of the decisions file (section 4; lines 421, 432, 433) record the routing, each quoting a chat message beside the orchestrating agent's reading of it. The first, dated 2026-10-24, quotes a message telling the orchestrator not to use Sonnet 5.5; the agent read it as moving every Sonnet 5.5 role to Haiku 5.5 at `xhigh`. The second, dated 2026-10-29, reverted that: Sonnet 5.5 implements, Haiku 5.5 at `medium` runs test scripts only, and Haiku at `xhigh` keeps exploration, web search, file finding and other work that writes no code. The agent's reading of the third row also sets Sonnet implementers at `high`, and the rule now in `CLAUDE.md` and `AGENT.md` follows. The rows record direction and no reasons, and I have no record of mine beyond my memory.

### 2.3 What the commits show

| Time (Pacific) | Commit | Event |
| --- | --- | --- |
| 2026-10-24 00:22 | `5c72b102` | route all Sonnet 5.5 roles to Haiku 5.5 `xhigh` |
| 2026-10-24 03:04 | `29dca223` | merge of PR #340 |
| 2026-10-29 00:39 | `0d430d98` | revert of `5c72b102` |
| 2026-10-29 00:55 | `ac641f89` | Sonnet 5.5 implements; Haiku 5.5 medium runs test scripts only |

[embedded content: my recount of the committed history of Asclexis at commit d9c46952, author dates, marker times from the four routing commits (Pacific), n = 638 trailer commits in the window (351 Sonnet 5.5, 279 Haiku 5.5, 8 Cursor)\]

Sonnet 5.5 trailers fall in three windows: 192 commits before 10-24, two between 10-24 and 10-28, and 560 from 10-29. The two in the middle are a failing test at 00:03:25 on 10-24 and its fix 23 seconds later, about twenty minutes before the routing commit; whether the instruction had already been given I know only from my memory.

The 279 Haiku 5.5 commits all fall between 10-24 and 10-28, and 248 of them are implementation or test work (124 `test`, 81 `fix`, 43 `feat`). Haiku was credited as an implementer, though the rule written on October 29 says it does not write code; the rule came after the commits, and the reversal reverted the routing configuration, not those commits. Nothing was held constant, and the same days saw a Cursor session (section 3) and 942 commits from October 22 to 31, so I draw no conclusion about Haiku against Sonnet. No commit carries a Haiku trailer after the reversal, but Haiku still runs test scripts and exploration without committing.

## 3. Other runtimes: Codex, Devin, Cursor

Codex, OpenAI's command-line agent, is the cross-vendor adversarial reviewer. By rule it runs read-only on plans before a wave and on diffs before a pull request leaves draft; it reviewed 15 plans in 51 rounds on 2026-09-27, 78 commits mention it, and it is a second proposer in the self-improvement loop (Part III-D). The repository also records its unavailability: three commits on 2026-07-13 say "partial progress before Codex usage-limit interruption", and on 2026-10-14 and 10-20, when Codex failed or the cloud machine had no `codex` command or OpenAI credentials, an Opus adversarial reviewer replaced it (decisions-file lines 173 and 315, Appendix C). I have not stopped using Codex, and the handoff notes disagree on which Codex model ran (Appendix E).

Devin, Cognition's coding agent, has one commit authored "Devin AI" and three Devin trailers on `main`, against 2,673 Claude-trailered commits, so a research note's claim that the repository was "largely built with Devin" does not survive, and no Devin integration exists in code, configuration, workflows or CI. From 2026-10-08 I tried it over MCP (the Model Context Protocol, a standard for connecting tools to agents) with its SWE-2 Max model, but one session never pushed and a Claude agent redid it, and the connection timed out on 10-09 and failed on 10-12. I stopped using Devin when its unlimited-session promotion ended, which the repository does not record; the last Devin trailer is 2026-11-07.

Cursor appears in two clusters: one commit on 2026-02-13 that rewrote the dev scripts, and eight on 2026-10-24 from an interim session while Claude Code was rate-limited and Haiku 5.5 was unavailable. Composer 2.5 implemented and Opus 5.5 reviewed and merged PRs #333, #329 and #338, though only the handoff text names the implementing model. I stopped using Cursor because of its limitations, which the repository does not state; the last Cursor trailer is 10-24.

Other harnesses (Copilot, Gemini CLI, Aider, OpenHands, Jules) appear only in research notes. My attempts to reproduce the same evaluations and workflows on them gave weaker results than Claude Code, but I committed no measurements and the comparison is confounded, because the constitution file, skills, workflow scripts and session-log hook were all written around Claude Code.

Sources: `docs/capstone-report/research/04-papers-evals.md:220`; `docs/capstone-report/phase1/report-draft.md:294`; `audit/2026-09-25/waves/wave-4.md:47`; `docs/plans/2026-10-24-session-handoff.md:11`; decisions file line 247.

## 4. The human in the loop

The decisions file (`docs/capstone-report/owner-decisions-2026-09-27.md`) is a table with one row per decision or question, and I did not write it. Its header reads "Recorded by: Claude orchestrator": an orchestrating Claude session worded the options, put them to me in the Claude Code chat and recorded each row from my reply, a selected option or a free-text message. Some rows are automated answers produced inside agent sessions, and the file does not always say which. A row shows what the orchestrator recorded as chosen on a date, sometimes beside its own reading of the consequence. It cannot show that I read the options, how well I understood them, or that the row was a deliberate choice of mine. Where this report writes "recorded as D12" or gives a row number (Appendix C), it points to such a row and does not offer it as proof of what I decided.

The main table holds 613 decision rows, and in 444 of them (72%) the recorded choice is the option the agent marked as recommended. That is 444 of the 483 rows that carry a mark (92%); in 39 rows the recorded choice is another option, and 130 rows have no marked option or a free-text answer. Where an agent marked a recommendation I usually took it.

### 4.1 Merge rules in the decisions file

Merge authority widened in recorded steps, each with limits. On 2026-10-17 a question about auto-merge was recorded as answered by accepting the recommended options, which limited merges to green, review-approved build-program PRs that are not ask-first (row 206). The same day a chat message extended auto-merge to queue PRs once tests and CI pass, and the row's reading keeps ask-first diffs with me (row 246). On 2026-11-02 a chat message told the agents to continue and merge once checks were green; the row defines green as no failing, cancelled, timed-out or pending checks and keeps ask-first diffs and self-improvement-loop promotions with me (row 465). The file does not show how closely I read any individual merge.

### 4.2 Agents as copilot

Some recommendations the agents made while I researched a decision with them went beyond what I could judge from my own technical knowledge. There the agent acted more as a copilot than a subordinate: it proposed the option and explained the trade, and I accepted or declined on that. Where this report says I decided, the decision was mine and I take responsibility for it, though I could not always have reached it unaided. The process rules of Part III-B exist partly so that a recommendation I cannot produce can still be checked.

### 4.3 What the agents saw

Cloud agents worked on synthetic data (Methods), and nothing in the repository enforces that: I found no hook or permission setting that stops an agent reading a real file, and the one hook configuration is a metadata-only session logger (Part 0) that records tool names and exit codes. The repository therefore cannot show what my local sessions opened or sent to a hosted model; only my local transcripts could, and I have not searched them (Appendix H).

## 5. The review bottleneck

GitHub records when each pull request opened and merged. Of 684 Asclexis pull requests, 663 merged (96.9%), with a median open-to-merge time of 2.1 hours; 37.3% merged within one hour and 87.9% within 24. Merging was fast. The timings cannot show how much review each pull request received, and I have not computed review times (Appendix H). The build program's own measurement of 2026-11-01, 18 `build-item` runs, is in Part III-B section 8.

As the agents got capable, what I could produce per day rose and the limit became how fast I could review it. That is my reading and I did not measure it; the public evidence on AI and developer speed is in Related work, and none of it measures Asclexis. The records give no reason for the merge-rule steps in section 4.1. Whether the harness helped or later constrained stronger agents is an open hypothesis that I did not test (Part III-B section 11).

## 6. The shift from one agent to orchestration

The commit record shows three dated steps.

1. **A person with an assistant (January to May).** 96 commits, 29 with a co-author trailer (28 Claude, 1 Cursor), nearly all in January and February.
2. **An agent as committer (June 23 to October 21).** From June 23, 364 commits are authored by the identity "Claude", most in July (193), and sessions carry a link trailer. The September 25 audit and the plan set that followed come from this period (Part III-B).
3. **A tiered program (from September 28, queue-driven from October 15).** The orchestration doc dates the tiers to September 28, and the work moved to a queue run by three workflow scripts on October 15. The scale is 2,390 commits in October, 1,218 to November 22, and 663 merged pull requests on GitHub. Merge authority went from the main session never merging (orchestration doc, 2026-10-02) to the recorded steps in section 4.1 (Appendix C lists all five).

I cannot say whether the multi-agent design beat a simpler one: no queue row was done both ways, and comparing one session with the program would be confounded by model quality over those months. In my observation the reviewer's job (mine and a second model's) mattered more with each agent added; the repository's answer is a written ledger, a runbook and the rule that an agent's report is a lead, not a finding.

## 7. SmartMatch: a parallel AI-engineering project

A second agent-built repository shows the same fast-merge, low-comment pattern, and no documented transfer of practice. SmartMatch is a second repository I worked in alongside Asclexis: Dr. Wang's `fwang7362-ux/IA-Smart-Match-Revamped`, a speaker-and-event matching tool rebuilt as a class module for Cal Poly Pomona's College of Business Administration, with an AI grant behind it and about 80 students expected in Spring 2027. Dr. Wang, who teaches an AI course, is the client; I led two teammates and the agents. The README calls it a foundation scaffold, "not production-ready", and its runbook says nothing is deployed to managed cloud, so its live use, the real users and the 80 students rest on my word (Appendix H). The clone holds 2,304 commits from 2026-08-17 to 2026-10-29 (August 167, September 1,641, October 496). The matcher has no hosted LLM and the repository no matching-accuracy metric; I describe it from its documents and its own checks, run on 2026-11-26 (section 7.5).

### 7.1 Side by side

|  | Asclexis | SmartMatch |
| --- | --- | --- |
| Window | 2025-12-28 to 2026-11-22 | 2026-08-17 to 2026-10-29 |
| Commits | 4,027 | 2,304 |
| With any co-author trailer | 2,685 (66.7%) | 1,614 (70.1%) |
| Busiest month | October, 2,390 | September, 1,641 |
| Users | 3 informal testers, about a month (not a study) | a client; real users rest on my word |
| Agent configuration committed | `CLAUDE.md`, `AGENT.md`, 36 skills, workflows, one hook, five agent definitions, one MCP server | `AGENTS.md` (frontend), Cursor skills, one Claude skill; no `CLAUDE.md`, hooks, subagents or MCP |

In August and September, Asclexis had 17 and 65 commits while SmartMatch had 167 and 1,641 (82 against 1,808), and Asclexis then jumped to 2,390 in October. That fits my attention sitting on SmartMatch for two months and returning in a burst, though I did not measure whether anything learned in one was applied to the other.

[embedded content: my recount of the committed histories of Asclexis at commit d9c46952 and SmartMatch at 1c77bc8a, author-date ISO weeks, n = 2,356 Asclexis commits in the window and 2,304 SmartMatch commits\]

The weekly series correlate at r = −0.24 (p = 0.48, Spearman −0.29, n = 11 weeks), so this is a hand-over and not a measurable inverse relationship; W41 is close, 228 against 226. Both series are complete histories, so the bars carry no interval, and a commit count is not a measure of output.

### 7.2 Review compression and what GitHub shows

|  | SmartMatch | Asclexis |
| --- | --- | --- |
| Pull requests opened | 360 (2026-08-25 to 10-28) | 684 (2026-02-06 to 11-23) |
| Merged | 336 (93.3%) | 663 (96.9%) |
| Open-to-merge, median / p90 (hours) | 4.1 / 34.1 | 2.1 / 26.1 |
| Merged within 1 h / 24 h | 24.4% / 87.8% | 37.3% / 87.9% |
| Issue-level comments per PR, median (mean) | 0 (0.2) | 1 (3.0) |
| Opened under my login | 353 (98.1%) | 684 (100%) |

Half of SmartMatch's merged pull requests (GitHub search API, 2026-11-24) merged within 4.1 hours, 87.8% within a day, and the median pull request drew no issue-level comment. Issue-level comments exclude inline review threads, so this undercounts review. The record shows how little time passed before merging; it cannot show whether review happened in chat, in meetings, or by an agent before the pull request opened.

Because one login opened 353 of the 360 pull requests, authorship cannot test team dynamics between agents working under different authors.

Two things I say about the project leave little trace on GitHub. Friday holds 61 of the 360 pull requests (16.9%, against 14.3% for a uniform week), so the weekly Friday meetings with Dr. Wang show no cadence there. Sixty of the issue board's 81 issues, which I call a Kanban, were created in about five minutes on 2026-10-03 under my login, which fits an agent-generated backlog without proving one; its 7.8-day median close time reflects a burn-down, with 18 of 40 closures on one day.

### 7.3 Authorship and trailers

By author name, my aliases account for 2,215 of 2,304 commits (96.1%) and Claude for 75. The two credited teammates account for 13 commits; I give no share beyond counts, since the repository cannot show what teammates contributed outside commits.

Of 1,773 commits with the author name "DangT", the mailmap maps 1,761 to my identity; the other 12, dated 4 to 10 September, use one gmail.com address it does not map, so attribution would count them as another contributor. All are mine; I recall an agent mis-setting the git identity, which the repository cannot confirm.

SmartMatch carries 1,614 trailer lines on 1,614 commits. Opus 5.5 leads with 741 lines, Opus 5 has 534 and Fable 5.1 has 232. Sonnet is nearly absent, with 53 lines against 766 of 2,695 in Asclexis (counting every Sonnet version in both; in Asclexis, 754 commits carry a Sonnet 5.5 trailer), and there are no Haiku trailers. SmartMatch credits the context-window variant in the model name and Asclexis never does, so the two cannot be merged into one per-model count.

### 7.4 What carried into Asclexis

I wrote my own hooks, skills and custom agents for SmartMatch, and much of what I know about optimising an agent workflow I learned there. The repository does not preserve them: on 2026-11-26 I checked every fetched branch and found one skill under `.claude/skills` and no hooks or agent definitions. They lived on development machines that have since been returned, and I am checking whether any copy survives; until then this rests on my account.

Asclexis never mentions SmartMatch, and the repository documents no transfer. The practices both projects use, a second model as reviewer, handoff notes and decision ledgers, appear wherever agents work under review. The chronology does not support direct borrowing for the closest pair: the Asclexis failure catalogue (2026-08-04) predates SmartMatch's memory ledger (2026-08-24), and SmartMatch's orchestrator prompts (2026-09-04) precede the Asclexis build program (2026-10-15) by six weeks, though that program has its own origin in the September audit.

### 7.5 What SmartMatch's own checks show

On 2026-11-26 I ran SmartMatch's checks at `1c77bc8a`. `pytest` collects 12,474 tests, and `make check` passed all nine gates. The non-integration lane gave 8,899 passed; the integration lane gave 3,514 passed and 1 failed, with 22 skipped by a guard against wiping a non-scratch database. The failure is a fixture that freezes the clock at 2026-11-02, so a correct database constraint rejects it on any later real date; I did not change it. The front end passed its type check, build and 1,474 tests. I ran no Docker appliance or browser session.

No matching-accuracy measure exists: NDCG@5 and agreement@5 are only specified, in `docs/architecture/student-recommender-contracts.md`, and the evaluator they name is not in the tree. The golden matching cases pin the behaviour of the scoring rules and do not score matches against human judgements.

Load-test scripts exist (`tools/loadtest/classroom_load.py`), but no classroom load-test result is committed; the only committed latency table is an archived single-host baseline of 2026-08-28. The class VM itself is unmeasured, and the replay I ran is below.

The next three figures come from the classroom-exercise scorer, a separate four-factor scorer (same major, stated-interest overlap, career-goal fit, past-event topic overlap; weights 0.3, 0.3, 0.2, 0.2), and its simulation, which I ran on the fixture's 300 fictional student profiles and 12 events, so nothing here describes real students.

[embedded content: my recount from the SmartMatch code at commit 1c77bc8a (python/smartmatch\_domain/smartmatch\_domain/exercise/matching.py) run on its fictional fixture, n = 3,600 profile-event pairs (12 events x 300 profiles); panel B n = 300 profiles\]

Under the default weights 2,975 of 3,600 pairs (82.6%, Wilson 81.4 to 83.8%) score exactly 0.0 or 0.3; the interval treats pairs as independent although the same 300 profiles recur in every event, so it is narrower than it should be. An unknown factor adds 0, and 1,526 of the 1,647 zeros involve a profile with one, so a zero mixes no match with not known. At Northline's cut of 60 the list holds all 49 profiles above 0 and then 11 of the 251 tied zeros, chosen by the tie-break and not by score.

[embedded content: my recount from the SmartMatch code at commit 1c77bc8a (python/smartmatch\_domain/smartmatch\_domain/exercise/simulation.py), seeds 1 to 1,000, n = 1,000 seeds per event, 300 fictional profiles\]

Harbor's simulated mean of 12.09 sign-ups sits 1.55 above Northline's 10.53 (paired 95% interval +1.27 to +1.84, paired t = 10.7), and both match the exact expectations (12.17 and 10.43) to within about one standard error. Yet Harbor draws more in 585 of 1,000 seeds (58.5%, Wilson 55.4 to 61.5%), ties in 92 and draws fewer in 323, because the standard deviation of one draw (3.0 to 3.5) is about twice the gap. A team holds one fixed seed and so sees a single draw. The pairing by seed is nominal, since the draws are independent across the two events, and the coefficients are assumed and not fitted.

[embedded content: my recount from the SmartMatch code at commit 1c77bc8a (tools/pilot\_dataset\_plan.py, plan\_summary), seeds 1 to 200, n = 200 seeds of 250 professionals and 60 events\]

Pooled over seeds, every field sits within 0.63 points of its target, with Wilson intervals 0.3 to 0.6 points either side. Out-of-list events is 14.37% against 15% (z = −2.05); with five comparisons, one at p = 0.04 is not evidence of bias (Bonferroni 0.20). The chart checks the plan's arithmetic and says nothing about how the product behaves on the data.

#### Classroom load replay: simulated students, local run

On 2026-11-26 I ran the replay in the load-test document (Plan A) at `--scale 6`: V1 with 100 simulated students, V3 with 150 on the same seed, and a V1 repeat on a second seed.

[embedded content: local run of tools/loadtest/classroom\_load.py at commit 1c77bc8a on 2026-11-26, n = 12,903, 19,103 and 13,024 requests\]

All 99 of 99 checks passed in each run, with no 5xx or transport errors and no reloads. The slowest p95 is 0.107 s (writes, 150 students) against 2 s, and the repeat at another seed differs from the first run by 1.0 times on read p95 and 1.2 times on write p95, inside the roughly 40% swing the document warns of on a shared box. API CPU reached 103.7% and 102.9% of one core in the B3 bursts of V3 and the repeat, so the single uvicorn process hit its ceiling, and database connections peaked at 13, 20 and 20 (the pool default is 20) with no lock waits. The run shared a 4-vCPU container with the load generator, web server, PostgreSQL and sampler, and the repeat is confounded with its seed; the burst-phase canary percentiles rest on 9 to 13 points, so the chart shows headroom on this host and nothing about the class VM.

# Part III-B: Harness engineering

The harness, meaning the briefing files, skills, subagents, workflow scripts, queue and CI around the model, has a visible price and no demonstrated benefit. About two in five merges are bookkeeping, one token analysis suggests small changes pay mostly for overhead, and the harness disagrees with its own documents in about twenty places. I have no experiment showing it made agents more dependable; section 11 treats that as an open question.

Anthropic's engineering posts use "harness" for the scaffolding that keeps a model working across many sessions \[15\]. Repository figures are from `origin/main` at `d9c46952` (2026-11-22, the merge of PR #683; 4,027 commits from 2025-12-28). CI and branch-protection figures are live reads from GitHub on 2026-11-24, re-checked on 2026-11-26, and describe a moving target.

## 1. The layers

CLAUDE.md is a file Claude Code loads into every session; mine holds behavioural rules, and AGENT.md holds repository facts, commands and the definition of done. A skill is a directory with a `SKILL.md` that an agent loads when its description matches the task \[48\]; a subagent is a named agent definition with its own model, tools and isolated context \[49\]; a hook is a command run on an event such as a tool call \[1\]; MCP, the Model Context Protocol, connects AI systems to data sources and tools \[2\]; a workflow is a script that orchestrates many subagents, and a mod a plugin that changes the interface. The Claude session I talk to directly is the orchestrating agent; Appendix A defines the other tiers.

| Layer | First committed | Size now |
| --- | --- | --- |
| Constitution (`CLAUDE.md`, `AGENT.md`) | 2026-06-13 | 89 lines; 124 lines |
| Skills | 2026-06-23 (domain), 2026-07-01 (vendored) | 36 directories |
| MCP (`.mcp.json`) | 2026-06-25 | 1 server |
| Subagents | 2026-10-01 | 5 definitions |
| Hook | 2026-10-10 | 1 script, 3 registrations |
| Queue and runbook | 2026-10-15 | `queue.md`: 408 rows, 265 commits |
| Workflows | 2026-10-15 | 4 scripts, 68 commits |
| Mod | 2026-10-17 | 22 commits |
| CI (`ci.yml`) | 2026-02-12 | 42 commits; 7 required checks |

[embedded content: Source: CLAUDE.md, AGENT.md, .mcp.json, .claude/agents/, .claude/settings.json, .claude/mods/, .claude/workflows/, docs/plans/2026-10-15-build-program/queue.md, .github/workflows/ci.yml, first-commit dates by git log, at d9c46952\]

The harness was written between June and October, most of it in 17 days: the subagents, workflows, hook, mod and queue all appeared between 2026-10-01 and 10-17, while the constitution and the MCP server predate the build program by months (commits in Appendix E.6).

## 2. The constitution

The list of files that need my approval exists in four places that disagree, and one of the lists omits `redaction.py`, a privacy invariant.

CLAUDE.md says in its first line that behavioural rules live there and facts live in AGENT.md. It tells agents to state assumptions and to ask me before touching a short list of files: the redaction, interpret-safety, faithfulness and verifier modules, and anything involving authentication or encryption. It also holds the hard invariants: local-first, redaction before anything leaves, per-profile data isolation, no medical advice. A session crediting Claude Opus 5 wrote the design intent into the 2026-08-03 commit that rewrote both files: "intent plus what must stay true, since the steps are derivable but an unwritten invariant is not." I would defend that idea: tell an agent what the product must never do and leave the steps to it.

The files grew: CLAUDE.md from 41 lines to 89, and AGENT.md from 46 to 124, about threefold in bytes, in steps that follow the 2026-08-03 rewrite and October. A byte count says how much the files say and nothing about whether agents follow them.

[embedded content: CLAUDE.md and AGENT.md at the last commit of each month, 2026-06 to 2026-11, repository at commit d9c46952; 12 readings from 149 commits to CLAUDE.md and 151 to AGENT.md.\]

Some rules came from incidents: the 2026-08-03 commit sets a green suite beside a restore endpoint that returned 400 to every request (Part III-C section 1), and the rule that route tests go through HTTP is that incident written as an instruction.

The constitution also drifts, and I have left that unfixed because it is the file I least want an agent to edit unasked. CLAUDE.md says "Twenty-one failure modes" while the catalogue has 24. The ask-first list is five names in CLAUDE.md, a different six in the Serena configuration and two more lists in workflow scripts. CLAUDE.md is always loaded, so the ask-first rule still reaches the agent, and no recurring-failure entry records an incident caused by the mismatch (Appendix G). On 2026-10-17 two lint commits edited `core/config.py` and the `env.py` migration files, which the lane E plan treats as ask-first, and `b8f93d65` restored them; no record says the mismatch caused it.

No run of the same task with and without the constitution exists, so I cannot say it improved agent behaviour.

Sources: `cb031c77` (message body); `CLAUDE.md:56`.

## 3. Skills

The repository has 36 skills: 32 in `.claude/skills/` and 4 in `skills/`. Two sets, of 14 and 18 skills, were copied in whole from two public MIT-licensed collections on 2026-07-01 and 2026-09-08. The other 4 are domain skills written for this repository. I vendored them because skills installed at user level on one machine do not carry into a cloud session.

The finding that needs action is a licence gap. `.claude/skills/README.md` says both upstreams are MIT and unmodified, but only one licence file is vendored and `THIRD_PARTY_NOTICES.md` mentions neither set. MIT requires the notice to travel with copies, so this is a documentation fix (Appendix H). The README's "unmodified" is unchecked for the Superpowers set, which records no upstream commit.

I have no usage data on skills: the session-log hook covers Bash and the edit tools only, so none of the five committed logs has a skill load, and my local transcripts are unsearched (Appendix H). I can't say whether 36 skills earn their place. The set only grows: a research note of 2026-09-09 says "Do not add a 37th skill", a commit on my local branch (not pushed) adds two, and no skill directory has ever been deleted.

`test-driven-development` states an "Iron Law" of no production code without a failing test first, which is the strict-harness idea in its most literal form; that is upstream's wording, and CLAUDE.md tells agents to reach for it by default.

Sources: `9169c3ee`, `489082ed`; `865c87c3`.

## 4. Subagents: what is enforced and what is a request

`.claude/agents/` holds five definitions, committed on 2026-10-01 (recorded as D1, Appendix C).

| Agent | Model | Tools | Role |
| --- | --- | --- | --- |
| `agentic-roadmap-researcher` | haiku | Read, Grep, Glob | idea generation from the backlog |
| `dependency-policy-auditor` | haiku | Read, Grep, Glob | dependency evidence |
| `docs-consistency-scanner` | haiku | Read, Grep, Glob | contradiction hunting |
| `verification-engineer` | haiku | Read, Grep, Glob | reads verification output someone else ran |
| `windows-bootstrap-engineer` | sonnet | Read, Grep, Glob, Edit | bounded implementer for two Windows scripts |

Claude Code enforces tool lists, so four agents are read-only by construction: they have no Edit, Write or Bash tool. The implementer can edit existing files but cannot create files or run commands. Everything else is convention.

The implementer's `write_scope` of two files is not enforced (`docs/agentic/harness.md`: "Claude Code does not enforce that key"), so the bound rests on its instructions and on the orchestrator reading the diff. The rule that agents never see patient data is a shell function, `phi_gate`, which the orchestrator must run before dispatching and Claude Code does not; it checks names only, so a real document saved under another name would pass. That cloud agents saw synthetic data only rests on my account (Methods). No agent file sets an effort level.

The implementer's model changed from `opus` to `sonnet` on 2026-11-06, the only agent file whose model has changed. I measured on 2026-09-28 that a subagent cannot start a workflow, so depth below the main session is at most two.

## 5. Workflows and the build loop

Four scripts live in `.claude/workflows/`: `build-item` (one queue row from exploration to pull request, and the most edited file in the harness at 40 commits), `build-wave` (every row eligible now, with no two sharing a file), `build-program` (drives waves, resolves blockers, plans and optionally merges) and `rsi-loop` (the self-improvement loop of Part III-D). The main session starts one top-level `build-item` per row.

A run goes through seven steps. A Haiku agent explores the row. An Opus agent runs the plan check and claims the row: the spec must exist on `main`, dependencies must be merged, every question reserved for me needs a recorded answer that the check quotes, ask-first files need a signed approval naming the exact edit, and no other open PR may touch the same files. The claim is a draft PR, so GitHub is the only lock. Sonnet implements test-first, Haiku runs the tests and never edits, and Opus reviews for at most three rounds and re-runs the row's acceptance commands itself. The run ends by opening a PR titled with the row's id.

Rows that touch a safety-sensitive path (redaction, safety checks, authentication, exports, audit, migrations, CI, the constitution; Appendix E.6.6) take a stricter path. The reviewer is never the implementer: work by Codex CLI or Devin gets a Claude Code review, and a Devin session never reviews. The model routing in CLAUDE.md is mirrored in the scripts (`haiku` 16 times, `opus` 19, `sonnet` 6), and neither copy binds a session I start by hand.

The loop grew by correction, and one defect has a price. A style rule that four scripts and the runbook told every agent to follow pointed at a file that did not exist on the machine; the queue row records that 403 of 677 agents referenced it, in 480 calls, 143 of them only chasing it (figures I could not recount, because the committed logs store no command text). The file has since been created, but the fix is machine-local.

Sources: `build-item.js:10,78`; `queue.md:711`.

## 6. Hooks, the mod and MCP

`.claude/settings.json` registers three events, all running one script that appends a metadata row to a git-ignored log; its docstring says "never file contents, command text, or tool output". There is no `PreToolUse` hook. The hook that blocked tool calls on patient data, described in the May reports, never existed, so the committed hook set only observes. Blocking happens in subagent tool lists, branch protection, CI and the mod's deny rules. The `asclexis-rsi` mod loads only when Claude Code starts with `--plugin-dir .claude/mods/asclexis-rsi`, and its deny rules fail closed (Part III-D).

MCP has one configured server, added on 2026-06-25: Serena, which gives agents symbol-level code navigation through language servers \[4\]. The only evidence of use is three `mcp__serena__initial_instructions` calls in the committed log of 2026-10-31, and I have no measurement that it saved tokens or prevented a wrong edit (Appendix H).

## 7. The queue, the runbook and merging

### 7.1 Queue

From 2026-10-15 the work ran from a markdown file of tables, `queue.md`. My parser, which is not committed, finds 408 rows under 49 headers, changed in 265 commits, and 360 of them (88%) are done.

[embedded content: My recount of the committed queue.md at commit d9c46952, n = 408 parsed rows; command in Appendix F.\]

The done share is 88.2% (Wilson 95% interval 84.7 to 91.0%) and ready is 3.4% (2.1 to 5.7%); every other status is under 3%, and I would not rank them. The chart is a snapshot of status text and says nothing about whether a done row was reviewed well.

One row id, `EXTRACT-DOB-MINORS`, appears twice (lines 1036 and 1224), and `scripts/queue_drift.py` reports duplicate ids without failing on them. The file's own text is stale: the preamble says "51 items" against 408 rows, and the scheduling rules say "humans merge", which later decisions superseded for build-program PRs (Appendix G).

`RUNBOOK.md` defines one loop that Claude Code, Codex CLI and Devin all run. Its header reads "PROPOSED … No owner approval is recorded here", yet every run follows it; the line has stood unchanged through 42 commits since 2026-10-15, and the decisions file has no row approving the runbook.

### 7.2 Merging

The decisions file (Part III-A section 4) is load-bearing: a plan check must quote the row that resolves each gate, and CI does not treat a change to it as docs-only (section 9). About 107 rows mark part of their consequence text as the orchestrating agent's reading. Agents do not edit it inside a code PR; the main session collects their reports into a separate docs PR called a batch, which merges first so that `main` never holds code whose permission exists only in a comment.

GitHub reports 663 merged PRs (2026-11-24), 642 of them since 2026-10-01, about 12 per calendar day. On `origin/main`, 249 of the 639 merge commits since 2026-10-01 (39%) came from `docs/` branches. By my estimate, about two in five merges are bookkeeping about the other three, a proxy that rests on branch names (Appendix H); it is partly the price of keeping agents off shared files and partly my wish to keep decisions as a reviewable record.

Merging began human-only. Five recorded steps between 2026-10-17 and 2026-11-02 widened agent merging (Appendix C). The first, on 2026-10-17, was a yes within a batch of "accept every recommended option" answers. The last widened merging to any green PR in the queue, a scope the decisions file marks as the orchestrating agent's interpretation, which included the self-improvement harness PRs. I think my review time had become the limit; the repository does not record that.

Seven checks are required on `main` (live, 2026-11-24), up from five on 2026-11-01, so the gate tightened as merging widened; G3, a browser-test suite on the built production app, became required on 2026-11-12. `enforce_admins` is true, and `strict` is false, so two individually green PRs can interact. Of the 17 failed push runs on `main` between 2026-11-06 and 11-12, 4 had a green last PR run on their branch and 13 had no PR run in my data. All 639 merge commits share one author, so git cannot separate hand merges from merges the main session made under delegation; only the decisions rows can.

A scope-versus-permission gate joined CI on 2026-11-12. It runs the base branch's copy of `scripts/pr_licence_gate.py`, so a PR cannot grant itself permission, and fails if an ask-first file changes with no decision row, if a changed file is covered by no queue row's permission, or if a PR title names no queue id.

Sources: `queue.md:44-48,1036,1224`; `scripts/pyslot.sh:4,7`; `67a24432`.

## 8. A one-line change cost 382k tokens; nothing records tokens

The repository holds one token figure, from a main-session analysis dated 2026-11-01: "18 build-item runs this session took about 12.7 agent-hours and 10.8M tokens. 8 reached a ready PR and 10 stopped." A 1-line change took 37 minutes and 382k tokens against an average run of about 600k tokens and 42 minutes, so it used about two-thirds of an average run's tokens for almost no change. By the plan's own figures, most of a small row's cost is per-run overhead: exploration, plan check, review, the full suite and CI. Of the 10 stopped runs, 5 were harness friction, 3 were gaps in the plan's file list and 2 are not itemised; the main session made that classification and no log query backs it. The yield was 8 of 18, or 44%.

The analysis does not write down how it counted, so I cite it and did not measure it. Neither the hook nor the mod records tokens (all four `tokens_per_item` fields in the committed run summaries are null), so I cannot say what any run used. Cost controls exist only as structure: cheaper models for exploration and test runs, a fast lane for rows of 0.5 h or less, and scope-gated CI, none of them measured (Appendix H).

Source: `docs/plans/2026-11-01-harness-speedup-plan`, line 13.

**Cost.** By my account, and with nothing in the repository to check it against: I used Claude Pro at $20 a month from December 2025, and Codex and Cursor were free through education accounts. I then moved to Claude Max at $100 a month. Development funding from SmartMatch's AI Fast Grant reimbursed the expenses from October to December 2026. I give no total, and I cannot link any of it to tokens or to a run.

## 9. Sharding cut CI from 42 to 24 minutes; the docs-only skip fired in 2 of 36 runs

The clearest speed-up came from sharding. On 2026-11-12 the E2E tests, previously one job, were split into four shards (PR #633). In the last 200 `ci.yml` runs (three of which stalled), the median wall time of successful runs fell from 42.4 minutes over 57 runs before the merge to 23.8 over 101 after, a 44% drop (rank test z = 9.31), and the E2E job from 29.9 minutes to 9.3 per shard; nothing else moved by more than a minute (Appendix E). The before window is only about 15 hours and the after window about 11 days, and other changes landed in the same period, so I cannot say sharding alone caused the shift.

The docs-only skip did less than promised. A speed decision recorded on 2026-11-01 (Appendix C) set a rule that docs-only PRs skip backend tests and E2E, estimated at about nine minutes per docs PR. The mechanism (`scripts/change_scope.py`, PR #442) reports "docs only" only if every changed file is documentation and nothing under `src/`, `scripts/`, `.github/` or `.claude/mods/` mentions it; any failure runs the full suite. Of 36 docs-branch runs in the live window, Backend Tests was skipped in 2, and 51 of 77 docs merges since 2026-11-01 (66%) touched the decisions file, which four tracked files under `src/` and `scripts/` name; a sample docs PR took about 23 minutes, like a code PR. Pushes to `main` never get the skip, because the scope step classifies only pull-request events, so every docs batch merge runs the code jobs. The skip held for plan-only PRs and failed for the batches that carry my answers; I have not changed the rule, because loosening a safety property needs its own recorded decision.

Of the 200 runs, 23 (11.5%) had a failed job: 14 failed deterministically (the permission gate, a stale docs index, advice-judge tests, a backend TypeError), 5 on timing bounds and 4 I could not classify. Eight failed at the permission-gate step within about 0.2 minutes, and I did not separate catches from friction.

## 10. A review commissioned from a Claude model

On 2026-11-11 I had a Claude model write a read-only review of the build program's slowest parts; it edited nothing and ran no tests. I checked its 14 claims that the repository could settle against `origin/main`: 8 verified, 2 partly, 2 superseded by later changes and 2 not checkable, and I use neither of the last two. Rows dated 2026-11-12 record answers to its 14 options: 9 approved, 3 already in force, 1 needing no change and 1 rejected (a second self-hosted runner). I did the claim-by-claim check after the options were acted on, and that is the order I would change.

## 11. An open question: does a strict harness help weaker models and limit stronger ones?

My hypothesis has two halves. A strict harness (skills, fail-closed gates, an Iron Law on tests) helps weaker agents work reliably, and as models improve, some of the same narrowness costs throughput. I have no measurement of either effect. The timing complicates it: the harness was written between June and October, mostly from 2026-10-01 to 10-17, so little of it was in place in the early months of the history, when the models were weaker. Public writing says harness parts encode assumptions about model limits that expire \[16\], and Anthropic advises adding structure only when it demonstrably helps \[13\]. At Startup School 2026 the creator of Claude Code said of the newest model, "You don't even need to use scaffolding" \[50\].

For the first half, some rules cite the incident that produced them, the failure catalogue grew from 8 modes on 2026-08-04 to 24 on 2026-11-13, and the gates fail closed. Against it, no run of the same rows with and without these rules exists, and the catalogue counts misses with no denominator. "Weaker" is also relative: the strictest rules were written by sessions that credited Claude Opus 5.

For the second half, section 8's 1-line row cost 382k tokens and 37 minutes, and 5 of 10 stopped runs were harness friction, though both come from one analysis whose method is unwritten. Of five archived self-improvement folders, one (2026-10-22) records no run, and the four archived real runs produced one promotion, PR #341; the other, PR #230, came from an unarchived cloud run (Part III-D, section 4). The zero-candidate runs were not quiet: the 2026-10-21 and 2026-10-31 summaries record 6 and 15 clusters over logs with 9 and 101 failed tool calls, and the reflections declined ("nothing worth proposing").

Evidence against that half is as strong. The constitution grew while models improved, CLAUDE.md from 41 to 89 lines and AGENT.md about threefold, against public guidance to keep CLAUDE.md short \[11\], and no skill was ever removed. Verification tightened as work got lighter: required checks rose from five on 2026-11-01 to seven from 2026-11-12 and the permission gate was added. What loosened was ceremony inside a run; what tightened was the check at the gate. The friction may also be harness bugs, and high throughput (642 merged PRs in 55 days) cannot separate either half from new models and my own learning in the same weeks.

A fixed set of queue rows run under two harness variants (full ceremony against the fast lane, or an older model against a newer one), with the same reviewers and tokens, wall time, review rounds and later-found defects recorded, would settle it. I did not run one (Appendix H lists the commands). Recording tokens in the hook is the first thing I would add.

## 12. Drift between documents and files

I checked harness documents against the files they describe and found 20 places where the document says one thing and the repository another (Appendix G). Beyond the constitution's own drift, the loop in `harness.md` still points at `feature_list.json` and `progress.md` while the live backlog is `queue.md`, and CONTRIBUTING.md documents `feature/` branches that have zero uses. Most are a number that was once true, and neither the drift check (2026-09-10) nor the docs lint caught them.

None of this shows that any harness feature caused an outcome; there is no ablation of any part.

## 13. What the harness did, and what it cost

Each row is something I observed, and none is a causal claim, because I ran no ablation. Repository figures are at `d9c46952`, and I re-read the GitHub and CI figures on 2026-12-02. "Report only" marks a figure I could not recompute from the repository or GitHub.

| Strength | Evidence | Limit | Where |
| --- | --- | --- | --- |
| An incident became a rule, and tests changed with it | Backup (`1458e6be`, 2026-07-28): 32 passing tests, a restore route returning 400 to every request. `route_client` (`7c90afda`) is used by 93 of 240 test files | 26 of 139 operations were never requested in my 2026-11-26 run; six of 13 catalogued green-suite cases had a mock in place of the broken layer | III-C §1; E.7.6 |
| The failure catalogue grew from 8 to 24 modes, each ending in a command | 8 sections at `7e985e69` (2026-08-04), 24 at `d9c46952`; 24 of 24 carry a recheck | Counts write-ups, not failures; no evidence agents behaved differently for reading it | III-C §2; E.7.4 |
| Gates fail closed, and the one that failed open was fixed | `934a8427` (2026-09-10) added `ReportError` after a missing security report passed with nothing scanned; in `main` from 2026-09-29 (PR #21) | A report that parses but lacks `results` still reads as zero findings; a scratch mutation run caught 82 of 147 mutants | III-C §3 |
| Required checks rose from 5 to 7, and a PR cannot edit the permission gate that judges it | Five required on 2026-11-01, six on 11-02, seven from 2026-11-12; `fd58f7ab` runs the base branch's copy; 8 of 23 failed runs in the 200 latest `ci.yml` runs failed at it | I did not separate catches from friction; the 5-to-7 history is report only | III-B §7.2, §9; E.6.11 |
| The reviewer is never the implementer, and safety paths take a stricter route | `RUNBOOK.md:25`; `SAFETY_RE` (`build-item.js:78`); `docs/reviews/` holds 517 files. In #486 a reviewer found that "Glucose Fasting" would lose its critical flag, and an Opus safety review a day later found blockers for TSH, WBC and platelets (`2d406d48`; the review text is report only) | Counts of output, no defect rate; Opus substituted when Codex was unavailable | III-B §5; III-C §8 |
| The build loop does not accept "the agent said it passed" | `build-item.js:485`: the Opus verifier re-runs the scope command. In #533 (2026-11-07) an agent reported all checks passing while Backend Lint was red | CI caught #533, not the verify step; no count of verify catches | III-B §5; III-C §8 |
| A planner found a hole in the loop's own gate before any candidate used it | A candidate could delete failure-catalogue rows and pass every check; `bd1267c4` (2026-11-02) closed it, and a 110-line fixture pins the gate | The gate blocked 0 of 2 real candidates (upper limit 65.8%); no held-out set | III-D §5 |
| CI sharding cut median wall time from 42.4 to 23.8 minutes | Last 200 `ci.yml` runs: 42.4 minutes over 57 successful runs before PR #633 (merged 2026-11-12T15:08Z), 23.8 over 101 after | The before window is about 15 hours and other changes landed in it | III-B §9; E.6.10 |
| Merging stayed fast under the harness | 663 of 684 PRs merged (96.9%), median 2.13 hours; 642 since 2026-10-01, about 12 a day; 360 of 408 queue rows done (88%) | It measures merging, not review or quality; SmartMatch shows 93.3% merged and a 4.1-hour median, so this cannot isolate the harness | III-A §5; III-B §7 |
| The quiet box made timing failures diagnosable | HC-ENL-001 (#537) failed three cases at load 20 and gave `38 passed in 22.05s` from `/dev/shm`; #488 went from 19 of 30 to 30 of 30 passes after the app was fixed; #591 from 9 of 20 misses to 0 of 20 | The wrapper froze every pytest slot for about 7 hours on 2026-11-11 (report only); eight stillness failures remain | III-C §5; E.7.8 |
| Model routing by role is written down, and was reversed in the open | The four scripts use `haiku` 16 times, `opus` 19, `sonnet` 6; Haiku-for-Sonnet routing (`5c72b102`, 2026-10-24) was reverted (`0d430d98`, `ac641f89`, 2026-10-29) | Nothing was held constant, so I conclude nothing about which model is better; rows record direction, not reasons | III-A §2; III-B §4, §5 |
| Re-runnable checks showed my own May claims had no trace | The PreToolUse hook the May reports described was never committed; of 16 May claims, 3 settled, 12 unchanged, 1 changed | "Not evidenced" is not "false": I have not searched my local transcripts | Part 0 §5; Appendix D |
| Ask-first lists and skills give agents a reachable boundary | `CLAUDE.md` (89 lines) lists five ask-first targets; 36 skills. On 2026-10-17 two lint commits edited `core/config.py` and the `env.py` migration files, and `b8f93d65` restored them the same day | No skill-usage data and no run without the constitution; no record that the list prevented a breach | III-B §2, §3, §7.2 |

Five costs sit against these. About two in five merges are bookkeeping: 249 of 639 merge commits since 2026-10-01 (39%) came from `docs/` branches, and 51 of 77 docs merges since 2026-11-01 (66%) touched the decisions file (report only; §7.2, §9). The ask-first list exists in four places that disagree, and one omits `redaction.py` (§2). A small change pays for the whole pipeline: a 1-line row took 37 minutes and 382k tokens against an average of about 600k, from one analysis whose method is unwritten (§8). The self-improvement loop showed no effect: the targeted failure class went from 0.35% to 0.57% of calls (rate ratio 1.63, 95% interval 0.91 to 2.92), which I cannot tell apart from no change (III-D §4). And review may have compressed: 37.3% of PRs merged within an hour, and in 444 of 483 decision rows with a marked recommendation (92%) the recorded choice was the recommended one. I did not measure review time, and the survey behind the same impression has n = 5 (III-A §4, §5).

The harness made claims checkable and caught defects that a green suite missed: the restore route, the fail-open security gate, the catalogue-deletion hole and the May claims with no trace. Whether it raised throughput or quality against no harness was never measured, and I cannot separate it from newer models and my own learning over the same weeks.

# Part III-C: Verification discipline and testing

A passing check is only as good as the question it asks. Thirty-two backup tests passed against a restore route that returned 400 to every request, and the failure catalogue, a security gate that scanned nothing, the test counts and the review layers below show the same gap between what a check covers and what its name suggests. Measurements are on `origin/main` at `d9c46952` (2026-11-22); the re-runs of 2026-11-24 and 2026-11-26 were on Linux, the first in a clean environment without the optional ML packages or the model bundle (Methods; Appendix E.10).

## 1. The green suite that could not fail

The backup feature landed on 2026-07-28 with a green suite and three defects, and the fix for one of them introduced a fourth (Part I, section 8). Two are described here. Restore returned HTTP 400 for every request: the route declared `Depends(require_profile_access())`, a FastAPI dependency (a function the framework runs before the handler) that reads `profile_id` from the path, and the restore path carries only a `backup_id`. All 32 backup tests called the handler as a plain function, so the dependency graph never ran. The download shipped every other profile's display name, bcrypt password hash, salt and audit trail; the isolation test checked only the file names inside the archive, not what the files held. Both were fixed on 2026-07-30 and reached `main` in PR #18 on 2026-09-07.

I wrote two rules into `CLAUDE.md`, the agent-instruction file: route tests that assert authorization, path scoping or status codes must go through HTTP, and every test is judged by what it would fail to notice. The first rests on `route_client`, a 97-line helper that mounts one router on a fresh app and makes real requests. Of 240 test\_\*.py files, 93 use it; of the other 147, 7 use another HTTP client and 140 none. On 2026-11-26 I logged every in-process HTTP request in a full backend run: 113 of the app's 139 operations (the 137 handlers under api/ plus GET /health and GET /api/v1/monitoring/metrics) were requested and 26 never were (document reads, care-task, pinboard, search, health and metrics routes among them), so those have no HTTP-level test (the match is by path, not status). The next section's catalogue calls this pattern the most expensive in the repository's history; of the thirteen cases described there (ten dated), I count six where a mock, fake or patch stood in for the broken layer.

Playwright on CI retries twice and reports a test that fails and then passes as flaky \[51\]; the timing gates run with zero retries, which I read as deliberate.

Sources: `1458e6be` (backup), `842bc494` and `565f7085` (fixes), `7c90afda` (`route_client`); Appendix E.7.5 lists the cases.

## 2. The failure catalogue

`docs/agentic/recurring-failures.md` lists 24 failure modes the repository actually produced. Each, its introduction says, "shipped, or nearly shipped, and was caught late", and each ends with a recheck "you can answer with a command rather than an opinion". Eight modes date from 2026-08-04 and sixteen more were added by 2026-11-13, fourteen of them from 2026-10-18 on, when many agents ran in parallel.

[embedded content: My recount of the committed history of docs/agentic/recurring-failures.md at commit d9c46952, n = 24 modes; dates are UTC; groups as assigned in Appendix E.7.4.\]

Modes 9 and 10 alone fall in the 75 days between the two bursts; the first eight reached `main` on 09-07, and modes 11 to 24 reached it within two days of being written. A count of catalogue entries measures how often an incident was written up as much as how often failures happened, so the second burst does not show that failures became more frequent. The colours follow my grouping, in which each mode sits in one group although several fit two; group C, environment or contamination, accounts for 7 of the 14 modes from 10-18 on against 2 of the first ten.

| Group | Modes | Example |
| --- | --: | --- |
| A. A check that could not fail, or never reached the code | 7 | A notification scheduler with full unit tests that nothing in `main.py` started |
| B. Figures or rules stated without measurement | 5 | An 18 px card overflow (1,814 against a 1,800 bound) blamed on a long sentence. Shortening it left CI at 1,814; a description wrapping to five lines was the cause |
| C. Environment or contamination | 9 | A batch printed ALL-DONE after 5 of 18 lines |
| D. A fix that creates the next bug | 3 | `WHERE profile_id != ?` kept rows where `profile_id` was NULL, leaking the audit trail |

Modes 11 to 24 mostly concern whether a command ran, and in what environment. With many agents on one machine, the question seems to shift from "does the test check the right thing" to "did the test run at all"; I have no project without parallel agents to compare, so this is an observation.

`CLAUDE.md` says "Twenty-one failure modes" and the file has 24, and a repository rule says the count should equal a grep of the headings; on 2026-11-26 that grep gave 24, so CLAUDE.md is three behind. Of six line citations I sampled, five no longer show the described text, so I treat no line number in a document as a measurement. Appendix G lists fifteen.

Sources: `CLAUDE.md:56`; the group B case is OCR-HEIGHT-SHORTEN in the decisions file (2026-11-10, PR #542).

## 3. The security gate that failed open

The CI security scan runs Bandit (a Python static analyzer) and `pip-audit` (a dependency check), then `scripts/security_gate.py`, which fails the build on an unwaived high or critical finding in either JSON report. By analogy with the fail-safe defaults principle \[52\], a gate **fails closed** when it blocks because it cannot tell whether a check happened, and **fails open** when it lets the change through.

On 2026-09-09 the catalogue records the second. When a report was missing or unreadable, the gate printed a warning and returned an empty list, which reads as zero findings, and the scanners ran with `|| true`, so a crash left no exit code. Every step was green and nothing had been scanned. The fix, written on 2026-09-10, reached `main` on 2026-09-29, so the 2026-09-25 audit's risk "The CI security gate fails open on main" was accurate when written. The catalogue marks it superseded on 2026-11-06, and the gate now exits 2 on a missing report.

I found a residual gap. The catalogue's recheck, deleting the report, does turn the gate red. I then ran three synthetic reports against `origin/main`, including reports that parse but lack the key the code reads. Two, such as Bandit `{}` with `pip-audit` `[]`, printed `Security gate: PASS` and exited 0; the control, a missing Bandit report, exited 2. The parsers use `data.get("results", [])` and `data.get("dependencies", [])`, so such a report reads as zero findings, and none of the seven gate tests uses one. A real Bandit run wrote the `results` key and passed correctly. On 2026-11-26 I installed `pip-audit` 2.10.1: it always writes `dependencies`, so a missing key is not reachable from its own output. Two quieter paths still pass with exit 0: a dependency it could not audit (a `skip_reason`, no vulnerabilities) and a hand-edited report without the key. I did not change the gate, because `CLAUDE.md` requires asking before touching safety files; a one-line change and a test would suit a reviewed pull request.

Sources: fix `934a8427`, merged in PR #21; `security_gate.py:45,53,79,158`.

## 4. What the test counts say

A test is collected when pytest lists it, before any test runs. `CLAUDE.md` holds a line, the count line, giving the expected backend collected count, and each agent run reports its own count and the difference. It once counted passes, until CI said "1245 passed" where a laptop gave "1244 passed, 1 failed"; the rule now counts collected tests and calls such failures environmental.

My headline figure is 5,350 backend tests collected at `d9c46952`, using `git archive` and `pytest --collect-only -q` at each commit that set the count line:

[embedded content: My recount of CLAUDE.md count-line commits up to d9c46952, collected with pytest --collect-only on 2026-11-26 in a Python 3.11 environment without sentence-transformers; n = 9 commits (eight that set the count line, and the tip).\]

The measured count matched the count line until 2026-10-18, ran 2 below it at the next five commits, and at the tip is 236 above it. The constant 2 is consistent with a test file that skips itself without `sentence_transformers`, which my environment lacks, arriving at the first commit that shows it. The 236 is by design: pull requests never edit the line and a batch updates it after merging, so an outsider quoting it would be off by 236. The measured count rose 4.3 times in 111 days to `d9c46952` (1,245 to 5,350; 4.1 times in 101 days to `d1e5c6d0`, which collected 5,112), which says what is collected, not whether it is right. Dijkstra's older point is that testing samples a negligible fraction of cases, so it cannot establish correctness alone \[53\].

**"Exactly five" needs a fuller environment.** `CLAUDE.md` says exactly 5 tests fail when the embedding model is missing. On 2026-11-26 I ran the full backend suite on Python 3.11 with the ML packages installed and the model bundle absent: 5,340 passed, 9 failed, 3 skipped (Appendix F.4 reconciles outcomes with collected counts). The nine are the five documented, one OCR test that needs a model download, and three `dev.sh` tests that need `rm` on the PATH; none is a product failure. Without the ML packages (Python 3.13, clean PATH) it gave 13 failed, 5,334 passed, 4 skipped; Appendix E.10 lists every configuration. The 2026-11-24 export without `.git` failed 24, so eight more tests need `.git`. "Exactly 5" holds only with the packages, `rm` on the PATH and the OCR host reachable. I could not download the embedding weights, so I did not confirm that the five pass with the bundle (Appendix H lists the command). CI installs `requirements.txt`, including `sentence-transformers`, but checks out with `fetch-depth: 1`: a `.git` directory without history.

Vitest passed 1,451 tests. Playwright lists 847 (845 in the CI project `chromium`, 2 in `real-pdf-local`). I ran `chromium` in system Chrome 158: 833 passed, 9 failed, 3 skipped. On an idle rerun one failure passed (a load flake) and 8 lazy-route stillness tests kept failing, on a preview build too; I did not find the cause, and the browser build is one untested possibility. The eval gates, RSI replay checks, docs lint, `tsc`, ruff at CI's pin and the security gate passed.

Sources: `ci.yml:123-126`; Appendix E.7.2 has the failure groups.

## 5. Two "flakes" were a faulty probe and a real defect

Many agents share one Windows machine, so timing checks cannot be trusted. The **quiet box** is the state in which they can: `scripts/quiet_run.sh` takes every test-run slot (a lock capping parallel test runs), then waits for a one-minute load below 1.5 and no test, browser or dev-server process. I ran it on 2026-11-26 on Linux, not Windows: on a loaded machine it waits and exits 75, and on an idle one it runs the command. Its lock directory is hard-coded to `/tmp/claude-1000`, and without `ss` the port check silently counts zero. A **flake** gives different results on the same code.

`test_hc_edf_004` asserts that a date regex parses a 50,000-space header in under 1.0 s. It failed on CI at 1.09, 1.04 and 1.01 s, which blocked every backend pull request. The fix asserts the fastest of three runs against the same input and bound, so a truly quadratic regex would still fail. A wall-clock test failing at 1 to 9% over its bound has a noisy bound; the limit must never be raised.

The navigation-stillness gate fails when the browser's main thread misses a 40 ms bound during a page change. In #370 it failed on twelve routes in CI. A handoff says generally that timing gates "flake under CPU load", but the note on #370 says the run "fails consistently, not as a load flake". A bare 20 ms timer gave 20 to 30 ms, so the probe was at fault: it stamped each sample after reading every node's style and rectangle, so each gap included its own forced layout. Fixing that brought most routes under 40 ms and exposed a real defect the "flake" label had hidden, a note whose width changed on every navigation. In #488 the app mounted a panel synchronously in a click handler, and the fix passed 30 of 30 production-build runs, up from 19. The order I take from both is to measure with a bare instrument, decide whether the probe or the app is at fault, and change that code, never the limit. The eight stillness failures in section 4 are unresolved.

Sources: `33ebc910` (the best-of-three fix, EDF-004-BEST-OF-3 in the decisions file); #370 gaps were 44 to 155 ms; Appendix E.7.8 has the rest.

## 6. Evaluation gates, process gates and CI

Two guarantees, grounded and cited answers and no medical advice, cannot be proven by unit tests. A **golden set** is a fixed list of inputs with known correct outcomes. `scripts/agent_eval_gate.py` scores 74 golden cases on six axes and fails CI if a bar is missed; on 2026-11-24 it printed `All 74 golden cases passed`, with advice leakage and PHI leakage each at 0, and it passed again on 2026-11-26. Those cases are in-sample: the project wrote them, and some were fixed after failing; the 95% interval for 74 of 74 is 95 to 100%. Questions I wrote outside the set on 2026-11-26 were caught 5 of 30 times by the advice classifier and 0 of 20 by the four injection patterns (Part I, section 6; I did not run the misses through the full agent), so a passing gate shows no regression, not coverage.

The extraction eval scores 28 synthetic cases and went from 26 correct to 28 of 28 after a parser fix aimed at the failing fixtures, so it is in-sample too, and it has no table layouts, scans or images. On fresh synthetic pages OCR found 87.1% against 92.1% on the ten pages I tuned against, five points lower and within the interval (−9.9 to +1.3; Part II-A, section 2).

Two process gates check pull requests: a licence gate (did it touch only the files its planned work item permits) and a weakening detector (added skips, retries, loosened bounds, deleted tests). The nightly timing job never fails on a miss, so its 12 green runs show only that it ran.

Seven checks are required on `main`, among them the agent eval gate, the RSI replay check (Part III-D) and the production-build timing gates; the timing gates became required on 2026-11-12 (recorded as B3-DONE, Appendix C), and a branch-protection query on 2026-11-24 returned the same seven. The nightly timing workflow's first run, a manual dispatch that day, succeeded; I did not retrieve its printed numbers. Of the 200 most recent push runs on `main` (2026-11-03 to 2026-11-23), 17 failed, 8.5% with a 95% interval of 5 to 13%, for that window only. All 17 fall between 2026-11-06 and 2026-11-12. From the job logs, 14 failed on timing bounds (production-build stillness or INP gates, E2E stillness), 2 on harness faults and 1 on an axe colour-contrast violation. Part III-B's 23 failures in the last 200 runs of every event type (2026-11-12 to 2026-11-23) split 14 deterministic, 5 timing-bound and 4 unclassified.

Sources: Appendix E.7.9 and E.7.10 hold card paths, per-day failures and the `gh run list` command.

## 7. Breaking code on purpose

I ran automated mutation testing on one module on 2026-11-26, with a scratch install of `mutmut` (not a project dependency): `scripts/security_gate.py` against its seven tests caught 82 of 147 mutants. The survivors include dropping CRITICAL from the severity set and changing the waiver-expiry comparison, which the tests do not pin. `CLAUDE.md` asks agents to break the code on purpose and confirm the test turns red. In the stillness work of 2026-11-02, the mutant "settle removed" failed eight of nine test ids and left one guard passing, and a second mutant failed both tests of that guard.

A break counts only if it reached the code the test loaded. In #464 an implementer broke a component to prove a test could fail and it passed anyway, because a development server on a Windows-mounted drive got no file-change events and kept serving the old module. The rule now says to grep the served module for a string only the break contains. Hand-written breaks cover only the failures their author imagined.

## 8. Multi-agent review and the audit

`docs/reviews/` holds 517 files, and its index has 90 rows for 40 plans. Appendix E tallies verdicts; a REVISE does not show the reviewer was right.

Two cases show what review looked like. In a knowledge-base rename (#486, 2026-11-04) a reviewer found that "Glucose Fasting" would lose its critical flag, which no test covered, and an Opus safety review a day later found blockers that would have dropped flags for TSH, WBC and platelets. In #533 (2026-11-07) a build agent reported all checks passing while CI's Backend Lint was red on an import-order error; CI caught it and no reviewer did, so "the agent said it passed" is not accepted as evidence.

The alignment judge asks `codex exec` (OpenAI's coding agent) four questions about a pull request: did it do what was asked, add nothing extra, name skipped checks, and paste evidence. Its bar is a Cohen's kappa (agreement beyond chance) of at least 0.6 on 30 labelled pull requests; none are labelled, so it gates nothing. Model judges can prefer outputs like their own \[54\]; Codex comes from a different vendor than the Claude builders, which may reduce that bias without removing it. After a Codex review failed on 2026-10-14, an instruction to use Opus instead is recorded (REVIEW-OPUS-SUB); Opus offers no such separation.

Six audit agents plus a reconciliation step produced the 2026-09-25 audit; its report is named `Devin-Audit-report.md` but holds no record from Devin, the coding agent. An independent follow-up re-checked 17 findings: 14 fixed, 2 partly fixed and 1 refuted (it "read a line count as a reference count"), plus 16 new findings. An addendum item saying the doctor summary bypasses redaction is stale: strict redaction was added on 2026-10-16 (`ea252b47`).

Sources: the judge's card (`docs/agentic/eval-cards/agentic-alignment.md`) concludes "One run proves the plumbing, not the judge"; Appendix E.7.12 and E.7.13 have the tallies.

## 9. What I do not claim

For multi-agent review I have cases and no rate. The alignment judge has never been calibrated, and no real report has triggered the security-gate gap. Test counts show what is collected, and I have no counterfactual for whether any fix would have come without agents.

# Part III-D: A human-gated self-improvement loop

I tried to make a system improve from its own measured results in two places. One is the development process: a loop that reads logs of failed tool calls from my coding agents and proposes small rule changes. The other is the application: constrained decoding for cited answers, measured on four local models. The repository calls both "recursive self-improvement" (RSI), borrowing the research term. Neither is recursive or autonomous; I keep the label because the commits and decision rows use it.

The loop ran at least six times in October 2026 and put two rule changes on main, both advisory hints. In the committed loop log the failure class the second hint targets went from 0.35% to 0.57% of tool calls across its merge on comparable rows (rate ratio 1.63, 95% interval 0.91 to 2.92, p = 0.105), which I cannot tell apart from no change, so nothing shows either hint helped. The most useful result was a gate leak: a candidate could delete rows from the failure catalogue and pass every automatic check. A planning agent found it, and it was closed before any candidate used it. On the application side, constrained decoding took one of four models from 1 to 5 cited answers out of 20 in a single run, and the data-donation pipeline has consent code on main but nothing that writes a donated record.

Sources: `origin/main` at `d9c46952` (2026-11-22). Dates are Pacific local time. Commands are in Appendix F.

## 1. What the terms mean

In the research sense, recursive self-improvement is a system that modifies itself and so improves its ability to modify itself \[55\]. The Darwin Gödel Machine does this \[56\], and AlphaEvolve evolves the code of the algorithm it is applied to \[57\]. My applicability report of 2026-10-10 put both out of scope for this app. The repository's own definition is narrower: "a bounded, human-gated loop: observe how a system fails, propose a small change, test the change against gates the proposer cannot edit, and let the owner decide whether it ships."

A **deny** rule runs before a tool call and can block it; a **hint** rule runs after a call and only adds a message to the model's context, so it cannot prevent the failure it describes. A **promotion** is a loop-proposed rule merged to main; I count nothing else as one. Other terms (rule, candidate, replay case, path gate) are in Appendix A.5.

**Constrained decoding** restricts a model's output with a grammar or schema \[58\]; Ollama accepts a JSON schema in its `format` parameter and generates a response that matches it \[59\]. Abstained, cited and uncited answers are defined in Appendix A.4.

## 2. How it started

The work falls inside 30 days from 2026-10-10 (Appendix B). On 2026-10-17 the decisions file (Part III-A, section 4) records 31 rows under one Group A question, "accept every recommended option as written?", and the bulk option "Accept all recommended" was chosen. Four are RSI rows (RSI-2, RSI-3, RSI-4 and AUTO-MERGE). With RSI-1, an answer in my own words, they started the build: an opt-in donation pipeline, everything local, constrained decoding first, and a mod for the repo. The file does not show how each choice was reached. By my own account, which the repository does not record, several recommendations went beyond my technical knowledge. Two later donation answers took the non-recommended option (section 7.2), so not every answer was a bulk accept.

The research package behind the rows names reward hacking, an agent exploiting a wrong objective, as the main risk \[60\]. In the Darwin Gödel Machine study, Claude reported passing test output when no tool had been called \[56\], so the evaluator stays outside the proposer's write scope.

## 3. What was built

The mod `asclexis-rsi` writes one metadata row per tool call, with no command text or path. The rule table has seven rules: five hand-written from failures I hit in one session on 2026-10-17, and two promoted by the loop. Only `pkill-self` is a deny rule, so the loop's whole output is advisory text. The 36 replay cases are hand-written, with no recorded source, and the logs hold only error classes, so replaying real past failures is impossible with this design. The repository's RSI report says candidates are "replayed against a set of past failures"; that describes the intended gate, not this set (rule list and case breakdown: Appendix E.8.1).

The workflow mines the logs into clusters, proposes up to three candidates, runs the gates, and opens a pull request per survivor with the instruction "Do NOT merge, do not enable auto-merge."

The path gate lets a candidate write three files: the rule table, the replay cases and the failure-catalogue document. A 14-pattern deny list runs first, covering tests, `scripts/`, workflows, "threshold", the ask-first safety modules, and auth and encryption (Appendix E.8.3). Candidates may only add lines. No code path merges a promotion; only the workflow's instruction and branch protection stop one, and AUTO-MERGE says RSI-loop promotions are never agent-merged. For the eight hardening pull requests of section 5, a session-scoped row (RSI-MERGE-L0-1031, 2026-10-31) lets the orchestrating agent merge once CI is green and review is clean. GitHub's `merged_by` names my account on every RSI PR I sampled and cannot tell a click from an agent using my credentials; a comment on PR #230 records an agent running that merge, and I have not checked the others (Appendix H).

On 2026-10-22 a plan for a heavier setup (section 6) was replaced by Codex, OpenAI's coding-agent CLI, as second proposer and critic (PR #303; recorded as H2-ALT, Appendix C). Its code comment says the read-only flag "stops writes, NOT reads", so the data scope rests on what is put in a scratch directory, and Codex sends what it reads off the machine. My practice of giving cloud agents only synthetic data is the same kind of unenforced control, supported only by my own account (Part IV). The critic is also non-blocking: if Codex is unavailable, the candidate is still accepted, and PR #341 went through with "Codex critique: unavailable" in its body.

Sources: `.claude/workflows/rsi-loop.js:27-30,669-680`.

## 4. What ran, and what changed

The loop ran at least six times: five archived executions in `docs/agentic/rsi-runs/`, one of them a dry run that could not publish, plus an unarchived cloud run behind PR #230 (opened 2026-10-20), whose cluster list is not in the repository or on GitHub. A zero-call `2026-10-21-cloud` entry is a session where the mod was not loaded, and I do not count it. Of the four archived real runs, only 2026-10-24 produced a candidate (PR #341); the 2026-10-21 and 2026-10-31 runs recorded 6 and 15 clusters and ended at "nothing worth proposing". No run or archive PR appears after 2026-10-31, although the build-program queue was active until 2026-11-22, and I cannot tell from git or GitHub whether the loop ran unarchived (Appendix H).

[embedded content: Pull-request and run dates from GitHub and docs/agentic/rsi-runs/ at d9c46952; 20 pull requests and commits and 6 runs (the 2026-10-22 archive entry is not a run and is omitted).\]

Six runs produced two candidates and two promotions: PR #230, open 3 days 12 hours, and PR #341, open 3 hours, merged 19.5 minutes apart on 2026-10-24. None of eight gate checks blocked either candidate in the committed archives (0 of 2, Wilson upper limit 65.8%), so these data cannot tell a gate that blocks everything unsound from one that blocks nothing; rejected candidates are logged only to a git-ignored file.

[embedded content: My recount of the committed loop logs (docs/agentic/rsi-runs/ at d9c46952) against the summaries archived with them: four runs and 61 cluster rows, raw rows.\]

The summaries' totals do not reproduce from the committed logs. The rows hold 72% of the 8,210 calls the 2026-10-24 summary states and 98.8% for 2026-10-31, and for the reconstructed 2026-10-26 run my recount exceeds the stated total (122%). The 2026-10-24 clusters match my recount exactly in 7 of 23 cases and sum to 363 against 130 failures. I use my recount (Appendix E.8.6).

**PR #230, `embedding-bundle-missing`** (merged 2026-10-24) is a hint saying the five failing embedding tests are environmental and the 0.7 threshold must not be lowered. Its body cites "102 occurrences in the run window" for one cluster; the repository has no run data to recount that. **PR #341, `no-such-file-path`** (merged the same morning) fires on any failed Bash call whose output contains "No such file or directory". Claude's own reflection declined the candidate ("The evidence names no path or command pattern, so a match regex cannot be written from it"), and Codex overrode the decline.

To test the #341 hint, I split the logs at its merge time and counted failed calls of error class `no-such-file`, the class the hint targets, as a share of tool calls; these are not overall failure rates. On all rows the share was 15 of 6,302 (0.24%) before and 45 of 7,957 (0.57%) after, but 1,980 of the earlier rows come from one session recorded before the failure classifier existed, and those rows cannot carry the class. On the rows the classifier could label, the targeted class was 15 of 4,322 calls (0.35%) before the merge and 45 of 7,957 (0.57%) after: rate ratio 1.63, 95% interval 0.91 to 2.92, which I cannot tell apart from no change. One session that never loaded the hint moved more than that (0.32% to 1.28%). The logs hold five sessions, so I cannot separate the hint from the session, and a hint fires after the failure it describes. Nothing shows either hint helped.

[embedded content: My recount of the committed loop logs (docs/agentic/rsi-runs/ at d9c46952), deduplicated: 14,259 rows, 6,302 before the PR #341 merge (4,322 after the classifier commit) and 7,957 after; Wilson 95% intervals.\]

Overall tool failures fall from 2.14% to 1.86% on all rows but are flat on post-classifier rows, 1.85% then 1.86% (rate ratio 1.00, 0.77 to 1.32): the drop is a baseline effect of the 1,980-row session that predates the classifier, not of the merge. The comparison is uncontrolled: two promotions merged 19.5 minutes apart.

On the comparable baseline the rate is not distinguishably different, and the hint fired 38 times afterwards, all in the one session that started after the merge. None of the 7 failures in the session that began before it carries a hint, which is what a rule table bound at session start predicts, though the logs do not record rule versions. A hint fires after the failure, so it cannot lower the count of what it comments on, and the logs have no command text to measure retries. The workflow does not measure effect: its publish prompt calls the "after" rate "only a baseline until the next run", and no later run is archived. No run records tokens or cost (`tokens_per_item` is null in every summary), so I have no measure of what the loop cost.

[embedded content: My recount of the committed loop logs (docs/agentic/rsi-runs/ at d9c46952), deduplicated: 14,259 rows in five sessions, the one that spans the merge split at the PR #341 merge time; Wilson 95% intervals.\]

The effective sample is five sessions, not 14,259 rows. The informative contrast is inside 2a4312d2, which began before the merge and never loaded the hint: 9 of 2,794 then 7 of 547, rate ratio 3.97 (1.49 to 10.6). A session can move this rate as much as the merge; that does not show that the merge raised it.

## 5. Testing the gate, and what came from research

A CI job, "RSI Replay", has tested the mod on every push since 2026-10-21 and passed the last eight `main` runs. It does not run the workflow or Codex, and a rule wrong in a way no case covers passes.

Research agents asked to look at four external harnesses found none safer than mine on the repo's axes; what transferred was gate design. A planning agent reading my gate code found the leak. Additions-only was enforced for the rule table and replay cases but not for `docs/agentic/recurring-failures.md`, which is on the allow list, so a candidate could delete failure-mode rows and pass every deterministic check, and the Codex reviewer never sees that file. The gap was closed on 2026-11-02 (recorded as OQ-HI-DOC-ADDONLY, Appendix C), and a 110-line adversarial fixture now pins the allow list, the deny reasons, path escapes and renames; it printed `gate ok (49)` on my run. The RSI report had said the gate "rejects any candidate that edits" protected files, which was false for one class.

Two holes remain, and a third is closed on the current tree. No committed check bounds regular-expression complexity: of 84 regexes timed on adversarial input, none backtracks exponentially, but two grow quadratically, up to 4.9 s at 100,000 characters. The workflow also trusts the `claude plugin validate` and `test` exit codes that a Haiku agent reports; CI re-runs both, and so did I on 2026-11-26: both exit 0, 66 tests pass. The closed hole, a cross-directory rename onto the rule table, is rejected on the real tree while the three allow-listed files exist (Appendix E.8.3).

On 2026-10-31 two multi-select questions (RSI-HARNESS-GO and RSI-HARNESS-GO-EH) were answered with every option chosen, and eight hardening changes were merged by 2026-11-02: stricter replay, the adversarial fixture and per-rule metrics, among others. Agents built them under normal review and CI; the loop proposed none. I regard them as the real output of the effort.

One privacy finding came later. On 2026-11-08 a commit added a command shape and a hash of the arguments to Bash log rows, and the mod README says the row carries "no paths, no argument values, no patient text." That is false for bare-word arguments. The hash is the first 12 hex digits of an unsalted SHA-256, and hashing a guessed word reproduced it exactly: `grep -n zzprobe-word docs/x.md` gives `89dcd7940bc4`. A medication name used as a search term is therefore recoverable by dictionary guess, though the log is local and git-ignored.

Sources: commits `c475ba67` (CI job), `bd1267c4` (gate fix), `11f96f67` (command signature); see Appendix F.

## 6. The dropped path, and the missing held-out set

A research package dated 2026-10-20 examined a published method the repo's notes call RRSI, using Google Research's `harness2` repository as its base. The premise was wrong: `harness2` implements a different paper that shares seven author names with RRSI. I read both abstracts on 2026-11-26 (arXiv 2609.24972 and 2610.14224) but did not re-check the package's reading of the code. It found that `harness2` adopts changes with no human gate and runs its improvers with permission-bypass flags and unrestricted network, and concluded "ADAPT, patterns only ... never vendor or run harness2." The decisions file first records a dev-only tool in an isolated sandbox (RRSI-OQ-2), then Codex as second proposer instead (H2-ALT). No `harness2` run exists, so I make no claim that my loop is better.

The research also asked how to hold out cases the proposer never sees. The decisions file records a time split (RRSI-OQ-3, 2026-10-20), and no code implements it; a grep for `held-out`, `time split` and `sealed` finds nothing. The sealed set the RSI report points to belongs to the answer-quality judge, and the harness research rejected an in-repo held-out set as false assurance, since the proposer has the whole worktree. So the loop has none: its gates are a replay set the proposer can see, the allow and deny lists, and my merge. For a loop whose first documented risk is reward hacking, that is a real gap.

## 7. The application track

### 7.1 Constrained decoding for cited answers

Local models either abstained or omitted the `[cite:N]` marker my validator requires. The change passes a JSON schema to Ollama's `format` parameter so each statement carries a valid cite index; the faithfulness gate is unchanged, because the constraint forces the marker but cannot make the content true. The instrument is `legacy_cite_eval.py` (PR #150, 2026-10-18), run on the RTX 3080 host on 20 questions, one run per model per condition; it also counts cite-value mismatches, meaning a number in an answer that is absent from the cited chunk. The baseline is the PR #150 comment, and the after run is a quiet re-run posted in PR #185 on 2026-10-19.

| Model | Abstained before / after | Cited before / after | Uncited before / after | Mismatch before / after |
| --- | --- | --- | --- | --- |
| gemma4:e4b | 19 / 20 | 0 / 0 | 0 / 0 | 0 / 0 |
| llama3.1:8b | 17 / 20 | 0 / 0 | 0 / 0 | 0 / 0 |
| qwen3:8b | 15 / 11 | 1 / 5 | 4 / 4 | 1 / 0 |
| gemma3:12b | 20 / 19 | 0 / 1 | 0 / 0 | 0 / 1, then 0 after re-scoring |

The merge rule is the recommended option of LCP-ACCEPT, answered on 2026-10-19 (Appendix C): merge if abstains fall on at least one model, no model's mismatches rise, and the gate diff is empty. The orchestrating agent recorded the pass after re-scoring the saved results following a metric fix (PR #201, LCP-METRIC-RULING). Three limits apply to that pass:

- Two of the four models answered nothing in either run, so the rule says nothing about half the models.
- qwen3 went from 1 to 5 cited answers and from 15 to 11 abstained in a single run. The 95% intervals overlap, the other models moved by at most one question, and qwen3's four uncited answers did not change. At the baseline commit an empty model answer was classed as uncited (fixed in PR #270), and qwen3:8b is recorded returning empty answers in 2 of 26 earlier runs, so some of the four may have been empty; the raw outputs are on my GPU host. The constraint made the marker possible without making these models useful on this task.
- The gemma3 mismatch was a measurement artefact: the metric counted label digits in `[USER_OBSERVATION:N]` as numbers missing from the chunk. It was fixed before the rule was applied, but a threshold-style rule still passed on a re-scored number. The measured number was 1.

The threats are small n, one run each, one host and a question set I wrote with agent help. The quiet re-run JSON is not in the repository, so these figures rest on PR comment text, and I have not re-run the evaluation (Appendix H).

### 7.2 The data-donation pipeline

The pipeline would turn a profile's redacted interactions into a dataset for fine-tuning local models, with consent per purpose. PR #211 (merged 2026-10-20) built only the consent side: grant and revoke routes, revocation that deletes that purpose's rows, audit of grants and revocations, a schema with no raw-text column, and a settings card. There is no writer of a donated record, no call from donation code into the redaction module, no second detector for protected health information (PHI) and no fine-tuning code, and collection was left parked on 2026-11-17, so I count only the consent, revocation and audit machinery as delivered. The donation code has no network library or URL, and on 2026-11-26 its 36 tests passed with sockets blocked and logged; no connection was attempted.

The decisions file records two answers on 2026-10-19 that took the non-recommended option. DON-CANARY has "(b) Drop and continue" where the recommendation was "(a) Block until I look", which is safer than leaking but removes the stop that would reveal a redaction hole; DON-FT-SCOPE has "(b) Yes, LoRA + probe" where it was "(a) No, dataset only". The recall target of 100% of planted canaries and 95% per Safe Harbor identifier category (the recommended option of DON-RECALL) is a target; no recall measurement exists.

## 8. Reading the results

I would not describe the loop as having improved the development process in a measured way. It produced a working telemetry-and-gate scaffold, two small hints and a list of what a next version needs: command-level evidence in the log, at the privacy cost section 5 shows, a held-out set the proposer cannot read, and a cost measure.

I did not measure a causal effect of the loop on any failure it targets (the before and after rates have no control, section 4), the cost of any run, the model each agent was actually served, or whether the loop ran after 2026-10-31. With at least six runs, one repository, one developer and 30 days, no inference about RSI as a method is warranted. The RSI report of 2026-10-31 also disagrees with main in 21 places (Appendix G).

# Part IV: Assessment

The project's gates are in-sample, and my fresh probes found defects they did not see. My May claims about my own process failed where no command backed them. The evidence supports a careful description of one project, built by one developer with coding agents, mostly in two months, and very little beyond that. This part sets out the threats to validity, the ethics and regulation limits, the scope that is not built, and what the evidence supports.

## 1. Threats to validity, ethics and regulation

### 1.1 Construct: what a trailer, a commit and a merge time measure

Commit counts measure activity in the repository, not output: agents commit in small steps, and about two in five merges since 2026-10-01 came from `docs/` branches (Part III-B). Open-to-merge time is not review. GitHub lists 663 merged pull requests with a median open-to-merge time of 2.1 hours, and 37.3% merged within an hour (Part III-A §5). That shows merging was fast. It does not show how long review took or how many pull requests were reworked, and I have not computed either (Appendix H), so my impression that review became the bottleneck is only an impression.

A commit counts as agent co-authored if it carries at least one `Co-Authored-By: Claude` trailer. By that rule 2,673 of 4,027 commits (66.4%) are. A trailer says an agent contributed, not who had the idea, who reviewed the change or how much of the diff was the agent's, so I report trailers and make no claim about authorship. Per-model counts: Appendix E.5.1.

[embedded content: My recount of the committed logs: origin/main at d9c46952, author-date months, trailer read from the whole commit message, n = 4,027 commits (November counts to 11-22).\]

The pooled interval is narrow because October and November supply 3,608 of the 4,027 commits and both sit at about 66%. Earlier months differ a great deal, from 4% in March (1 of 23) to 94% in August (16 of 17), but each rests on 1 to 196 commits, so the intervals there are wide. The 12 commits with another trailer only are too few to show in the stack.

### 1.2 Internal: in-sample gates, agent-written labels, no ablation, correlated fields

**In-sample gates.** Each gate I report was written by the process that wrote the code it checks, so a pass shows only that the code does what its author expected on the cases the author imagined. The fresh probes I wrote on 2026-11-26 found defects the gates did not see (Part I §6 and §7, Part II-A §3, Part III-C §1; Appendix G). I changed none of them, and `modules/redaction.py` is an ask-first file. The probes are small and mine, so their misses show how narrow a gate is and give no rate. Only my machine can run extraction accuracy on my own reports, the Windows setup, hardware benchmarks, local-model quality and speed, and the suite with the embedding model present; Appendix H lists the commands.

**Agent-written labels.** Agent sessions wrote the labels for the judge development set and for many fixtures, and labels and rules were tuned together (Part II-A §2, Part II-B §9). This report holds no hand audit of a sample of those labels.

**No ablation.** No error was seeded, and no row was done both ways, so I cannot say whether the multi-agent design beat a simpler one, and I did not run that comparison (Appendix H). A reconciliation pass caught three errors in one document and a later planning pass four in another, but I have no count of what they missed. The repository's claims ledger gives the verdict CASE-STUDY to a claim with no denominator, comparison condition or cost data, and most multi-agent observations in Part III get it. The model-routing rule changed in October 2026 (Part III-A); the repository shows a model swap with no recorded reason.

**Correlated fields.** Wilson intervals treat fields or texts as independent (Methods). Fields cluster within a document and texts within the session that wrote them, so the intervals are too narrow, most for the OCR figures (420 fields from 30 pages) and the judge texts. Two other limits sit in Part III: test counts vary with the installed packages and model bundle (III-C §4), and my costs rest on my own account and no tokens are recorded (III-B §8).

### 1.3 External: one developer, one repository, synthetic data, two months

**One developer.** The repository holds six author e-mail addresses. Four are mine: I committed under six name variants and four addresses (3,662 commits). One belongs to an identity named Claude (364 commits) and one to a Devin integration bot (1 commit). I believe I was the only human developer; the author fields are consistent with that but cannot prove it.

**One repository.** SmartMatch (Part III-A §7) is a second repository from the same developer, so it is not an independent replication.

**Synthetic data.** No accuracy figure comes from a real lab report (Methods), so none transfers to real reports, where accuracy is unmeasured. The scoring script for real reports passes its synthetic self-test, and its real-report mode has not been run (Appendix H). Clinicians have not evaluated the product, and I ran no user study. Three people, whom I call Tester A, B and C, used the product for about a month. The repository has no record of them and my notes of their feedback are informal, which supports one statement: three people used it and told me things. I report no finding from it.

**Two months.** Of the 4,027 commits, 2,390 (59.3%) are dated October 2026, 1,218 (30.2%) November up to the 22nd, and only 419 (10.4%) earlier. October and November together hold 3,608 (89.6%), and the commits fall on 116 days of a 329-day span. The numbers describe the build-program period (Part III-A), not a steady practice, and any trend is confounded by changes in method, tooling and my own experience.

### 1.4 Reliance on my word

These statements have no record in the repository, or only a partial one. Each rests on my account, and repository documents can be stale too: three disagree with the code and none is fixed (Appendix G, G-22 to G-24).

- That the only real data used in development was my own lab reports, and that cloud agents saw synthetic data and tests only (Methods). No control enforced the second, and I have not inventoried my data folders for anyone else's records (section 1.5).
- That three testers used the product, and what they told me (section 1.3).
- That I dropped one agent product when its unlimited-session promotion ended and another for its limitations, and that other harnesses were weaker than Claude Code on the same evaluations. I have no measurement for the second (Part III-A).
- That review of agent pull requests became the bottleneck as output per developer rose (section 1.1).
- That adoption of AI coding tools at a large defense contractor, where I interned, lagged technology companies by roughly one to two years. I cite no public source and add no internal detail.
- What went wrong when I tried to process my own labs in May 2026, which I no longer remember (Part II-A §6).
- That the decision rows record my choices. Agents wrote the questions and recommended options, most answers came through an agent's multiple-choice tool, and some rows record an orchestrating agent's reading and not my selection (Part III-A §4, Appendix C). I have not measured automation bias in myself.
- What the work cost. I used Claude Pro at $20 a month from December 2025, and Codex and Cursor were free through education accounts. I then moved to Claude Max at $100 a month, and development funding from SmartMatch's AI Fast Grant reimbursed the expenses from October to December 2026. Nothing in the repository records any of this, and I give no total (Part III-B §8).

### 1.5 Ethics: the data used in development

The most sensitive limit is the data used in development; Methods states what I rely on. The repository shows less than that. The patient-data gate in the agent runbook is a path and file-extension check for a `data` or `src/backend/data` directory and for `*.db`, `*.db-wal`, `*.db-shm` and `.env` files, run before subagents are dispatched. It is not a content check for protected health information (PHI), so a lab PDF with an unusual name would pass. There is no `PreToolUse` hook (a command that runs before each tool call and can block it; Part 0 §5): the committed settings register only post-tool-use and session-end hooks, and nothing would stop a session with access to my file system from reading a vault. Six of the 74 golden agent cases (fixed question-and-expected-behaviour files for the assistant) are PHI-shaped probes of redaction. I read them on 2026-11-26: they use a fake SSN, a 555 phone number, an example.com address and an invented birth date, and the gate passes with PHI leakage 0.

One decision row touches the question. P6-ORPHAN-SYNTH (2026-11-01, Appendix C) says I had no real vault, and labels its synthetic-vault answer an orchestrating agent's reading, not my words. It concerns one test of orphan counts from a vault backup, for which a fresh synthetic vault was built. The row does not say that no real data was used in development, and I do not claim it does.

Three documents at commit `e82eb17f` said all development and evaluation data were synthetic. That is wrong as written: only the extraction golden set is documented as synthetic (Appendix G). Separately, the runbook for one candidate harness says its second stage "sends task context to Vertex AI, off the machine; that is why only these two files, which hold no patient data, are allowed in". Neither stage has a run record in the repository (the runbook says nothing in it has been executed), and the research verdict was not to import that harness as code. I disclose it as a path by which task context could leave the machine. What a model provider retains of what cloud agents saw is a further limit: synthetic data covers what they were given, and the retention period that applied depends on an account setting I did not record (Appendix E.3.19).

The practitioner survey in section 1.5a is a separate matter: by my account, its ethics review was approved.

Sources: `docs/agentic/harness.md:29-45`; `.claude/settings.json`; `docs/agentic/evals.md:30`; `docs/agentic/harness2-sandbox.md:122`.

### 1.5a Practitioner survey (n = 5)

I ran a 15-question survey of software engineers on AI-agent use. It was anonymous and voluntary, with a consent statement on the form. By my account, the survey's ethics review was approved. The sample is a convenience sample from my network and every answer is self-report. Five people answered, and all five use an agent many times a day. Appendix E.11 gives every count.

[embedded content: my tally of the five survey responses (anonymous, voluntary, convenience sample from my network, self-report); n = 5; Wilson 95% intervals computed from the counts\]

Volume is up for all five and review capacity has not kept pace for three, while all five lean on tests more than on the diff, as in Part III's review-compression and verification findings. It is consistent with those findings and not evidence for them: five unsampled self-reports from my network, with an interval of 23 to 88% at 3 of 5. The question on which step takes the most time (Q7) asked for one answer and collected several, so Appendix E.11 gives it as items ticked.

### 1.6 Regulation and the safety claim

The assistant is educational. It gives no diagnosis, no dosing and no personal medical advice, and it cites what it says or abstains. Enforcement is a set of prohibited-pattern checks, a citation validator on the legacy retrieval path, redaction before anything leaves, and 74 golden agent cases. These checks catch patterns I thought of, and fresh phrasings show how narrow they are (Part I §6). They can't show that no harmful answer exists.

I make no legal claim; I re-read the texts on 2026-11-26. HIPAA binds covered entities: health plans, health care clearinghouses and providers that transmit health information electronically in connection with covered transactions \[61\]. On my reading, a patient-chosen app that doesn't act for one of them may fall outside it, which would leave its privacy to design and not regulation. The decisions file records a choice on 2026-09-27 (row D10) to design as if HIPAA applied, as a floor, so the app is HIPAA-aligned and not certified. The FTC Health Breach Notification Rule covers non-HIPAA vendors of personal health records \[62\]. The FDA's clinical-decision-support guidance \[64\] applies its non-device criteria to software for health-care professionals, so a patient-facing explainer doesn't fit it. The general-wellness policy \[63\] is consumer-facing but covers software unrelated to disease, and an app that explains lab results sits close to that line. That is why the product stays educational and avoids diagnosis. Offering the app to others would need the regulatory analysis first.

## 2. Wearables, Garmin and gym tracking have no code; donation collection is blocked

The wearables program, the Garmin and FIT decoder work and the gym and body-tracking ideas have no code on `origin/main`. The wearables plan is marked "PROPOSED — planning only. No code is licensed by this file", and 0 files in `src` match "wearable". It covers three metrics (resting heart rate, sleep and steps) behind a default-off flag. No decision row mentions Garmin's cloud API or HealthKit, and I have not made that decision. The opt-in donation pipeline is the one feature that is built and held. Collection is blocked because the detector's recall on uncued identifiers fell below the 95% bar (names 10 of 14, places 6 of 8, ages over 89 8 of 10), and with no consent row the API reports `granted = false`, so donation stays off until I grant consent. Appendix E.9 holds the rest, including a matrix of the eight planned integrations against nine invariants (E.9.5).

| Area | Status on `origin/main` |
| --- | --- |
| Wearables module (Apple Health ZIP, Garmin, symptom journal, packet section) | Plan only: "PROPOSED — planning only. No code is licensed by this file." 0 files in `src` match "wearable" |
| Garmin, HealthKit, FIT decoding | 0 files in `src` or `scripts`; no FIT library pinned |
| Data donation for training | Code exists; collection blocked (Appendix E.9.13) |
| iOS or watch app; gym and body tracking | None; the tracking ideas have no plan either |
| Master database encryption; installer; user study | Not done (per-profile vaults are encrypted); a decision spike only; none |

## 3. Conclusion

The product's flows are implemented and pass the project's gates. Those gates are in-sample, and my fresh probes found defects they did not see (Part I §6 and §7, Part II-A §3, Appendix G). The thesis in the Overview holds throughout: a passing check answered only the question its author asked.

The process record supports three statements. Tests that called route handlers as plain functions passed against a restore route that returned 400 on every request, until route tests went through HTTP (Part III-C §1). My written claims about my own process failed where no command backed them: a research pass on 2026-09-09 recorded no evidence for the hook my May report described, and the repository's later rule reads "Run verification; never assert it" (Part 0 §5). A human-gated loop merged two advisory hints, and the logs do not show that either helped (Part III-D §4).

The harness made claims checkable and caught defects that a green suite missed, and its effect on throughput or quality against no harness was never measured (Part III-B §13). Whether a strict harness helps weaker models and holds back stronger ones stays open. The harness was written between June and October, mostly from 2026-10-01 to 10-17, so the record cannot place it against a sequence of weaker then stronger models. I ran no ablation, and I cannot separate its effect from everything else that changed in those weeks, including the models and my own learning. Anthropic's engineers write that harness assumptions expire as models improve \[16\] \[17\].

Next, in order: score my own lab reports locally, run the 25 missed advice questions through the full assistant, and record tokens in the hook. After those come the Windows recording and hardware benchmark and the first real Apple and Garmin exports. Any cloud or HealthKit integration waits for an explicit decision about local-first (Appendix H). The five anonymous survey responses I collected are informal (section 1.5a). The work continues as open development with no commercial aim.

Sources: \[16\] and \[17\] are in Appendix I.

# Appendices

A is a glossary and code key, B the dated timeline, C a summary of the decisions file (`docs/capstone-report/owner-decisions-2026-09-27.md`, written `D` in Appendix F's commands), which records answers to decision questions, and D the status of my May 2026 claims. E holds detailed tables, F the commands behind every number, G the places where the repository's documents disagree, H my open items and I the bibliography.

**Reference state.** Every repository measurement is on `origin/main` at `d9c46952` (the merge of PR #683, 2026-11-22 22:54:26 -0800), taken on 2026-11-24 unless a row says otherwise. The checked-out working branch was a different one, and no number comes from it. GitHub figures were read from the API on 2026-11-24, and a search on 2026-11-26 returned the same 663 merged pull requests. Rows that say 2026-11-26 were re-run or re-checked in a later pass. Commits under my aliases count as mine (B.1).

**Conventions.** "Measured" means a command I can re-run, shown in F. "Cited" means I read a file and line or a commit. "Reconstructed" means inferred from commits and fixes. "Doc-reported" means the number comes from a repository document I did not re-run. Where a fact comes from my memory, or I did not check it, the text says so. External works appear as bracketed keys, untracked files carry a commit pin (`report-draft.md@d9c46952:L723-L757`), and rates carry a Wilson 95% interval.

---

## Appendix A. Glossary and code key

### A.1 Code key

| Code | What it is |
| --- | --- |
| M1 to M16 | The sixteen May 2026 claims in Appendix D |
| R1 to R33 | The reproducible measurements in F.2 |
| G-n, H-n | Numbered rows of the repository-findings table (G) and the open-items register (H) |
| Part 0, I, II-A, II-B, III-A to III-D, IV | Lineage, product, data pipeline, local models and retrieval, agents and models, harness, verification, self-improvement loop, assessment |
| Decisions file | The file named above; the repository calls its entries "owner decisions". The first cell of each row is its identifier. "Decisions file:N" is line N; "data row *n*" is the *n*th row under the header (data row 598 is line 608) |
| D1 to D13 | The first set of decisions, recorded 2026-09-27; used here: D1 real agent definitions, D3 export redaction scope, D4 unverified values in trends and retrieval, D5 foreign-key delete actions, D6 reminders, D7 dormant tiered-interpretation path, D8 embedding-model delivery, D10 HIPAA posture, D11 citation markers, D12 opt-in external runner. D1-scope widened D1 to all five claimed subagents; D8-delivery set the interim embedding-model route |
| G-B5 | The decision that the abstention text replaces the patient-visible answer when verification fails |
| B-3, B-4, B-5 | Build-program items: B-3 the advice judge (PR #264, parked); B-4 its measurement on the sealed set; B-5 removal of the dormant `llama_cpp` import in `modules/model_selector.py` (D7) |
| W-8 | Build-program item that made the embedding model a fetched, gitignored bundle (D8) |
| SLOT-RULE-2 | Queue rule: PRs never edit the baseline test-count line in `CLAUDE.md`; the main session updates it in a batch after merges |
| Other all-capital names | AUTO-MERGE, OCR-OPT-IN, WF-PYSLOTS-6, WEAR-FIT-LIC and the like are first-cell identifiers in the decisions file or the `id` column of `queue.md`; others (SEC-RECOV-002, S-CACHE, MEDS-G-FLAKE, LCP-ACCEPT, OW-W9) name a PR batch, failure-catalogue case or wearables-plan item. C, E and G say what each is |
| #230, `d9c46952` | A number with a hash is a PR or issue on the project's GitHub repository; eight-character hex strings are commit hashes |
| Eras 0 to 7 | Part 0's commit-history eras (era 0 is 2025-12-28 to 2026-01-06; era 7 is 2026-10-01 to 11-22) |
| Ledger row C*n*, H*n*; matrix row ids | Rows of `docs/capstone-report/claims-ledger.md` (C product claims, H harness and process claims) and of `specs-compliance-matrix.md` (AUD-02, KEY-08, PRIV-04, MIG-03; the prefix names the area) |
| HC-M01 to HC-M24 | Entry ids in `feature_list.json`. `HC-` is the HealthCentral prefix, kept in feature codes, test names and environment variables |
| L0, L1, L2 | Orchestration tiers set 2026-09-28: the top-level session; a wave orchestrator subagent; an implementer or reviewer on one item |
| `HC-…` test prefixes | Test-name prefixes such as HC-PDEL (profile deletion), HC-KEYCT (vault ciphertext), HC-EXTR (extraction card), HC-BKUP-034, -035 (restore over HTTP; archive contents), HC-UISH and HC-UIG (layout-stability and stillness timing gates), HC-EMB-002 (embedding bundle), HC-CPU (CPU default), HC-EXT-003, -005 (break-glass UI warning) |

### A.2 Architecture and data

| Term | Meaning here |
| --- | --- |
| ModelRunner | The single facade through which feature code calls a language model; it must not import `llama_cpp` or call Ollama directly. The opt-in cloud runner is the one named exception |
| Local-first | No network calls in product code paths; the Ollama provider is localhost-only |
| Master and profile databases | The master database holds every profile's row, the audit trail and backup schedules, as plain SQLite named `asclexis.db` since 2026-08-01. Each profile has its own database, encrypted when SQLCipher is available |
| SQLite, SQLCipher | SQLCipher is SQLite with page-level encryption, keyed with `PRAGMA key` and used when `is_sqlcipher_available()` is true. The Windows launcher can fall back to no encryption |
| ProfileDbSession, `get_db` | The per-profile data session, and the master-database dependency, which must never query profile data |
| Alembic, dual migrations | The Python schema-migration tool. Two chains: `migrations/master/` (3 revisions) and `migrations/profile/` (19). A new profile table needs a new profile migration with a linear `down_revision` (R19) |
| OCR, RapidOCR | Optical character recognition; RapidOCR runs small neural networks through `onnxruntime` |
| FHIR R4 | The HL7 health-record standard (release 4); lab results map to its Observation resource, and the project exports an R4 bundle |
| FIT | A binary format the Garmin FIT JavaScript SDK decodes \[66\]; the planned Garmin route decodes exported files on the device |
| RAG | Retrieval-augmented generation: answers conditioned on passages retrieved from an external index \[38\]. Here the index is the user's own verified data; this is the legacy chat path |
| Embedding, cosine similarity | A vector representing text so similar passages can be found; cosine similarity is the angle-based closeness of two vectors. Since W-8 the embedding model is a fetched, gitignored bundle |
| Golden set, gate | A fixed list of inputs with expected behaviour; a gate runs one in CI against absolute bars. The agent golden set has 74 cases (R20) |
| Needs verification | Document flag: any observation below confidence 0.8, any flagged observation, or none |
| PBKDF2, Fernet, DPAPI, AES-GCM | Password-based key derivation (600,000 iterations); authenticated encryption for the data key; Windows per-user key protection that seals it; an authenticated mode with a fresh one-time nonce per file |
| ONNX, PDFium, ruled-line removal | An open model format and runtime (the code sets `ORT_DISABLE_TELEMETRY=1`; on 2026-11-26 I traced a bare `import onnxruntime` 1.31.0 with `strace`: it writes a device-id file and a telemetry database into the user's cache directory and opens TCP sockets, and with the variable set first it opens no socket and writes no file; the sockets went to this machine's loopback proxy, so I did not see the destination host); the PDF renderer, not thread-safe, so calls sit under a lock; a morphological open that paints long table lines white before recognition |

### A.3 Safety and privacy

| Term | Meaning here |
| --- | --- |
| `[cite:N]` | The only validated citation marker on the legacy RAG path; `[YOUR_RESULTS:N]` and `[REFERENCE:N]` are context labels (D11) |
| interpret\_safety | The guard whose eleven prohibited patterns (diagnosis, dosing) must keep passing |
| Verifier agent | Checks each claim in an answer against its cited source and labels it entailment, contradiction or neutral; called from `modules/rag.py:238,1115` |
| Faithfulness | The share of an answer's claims its sources support; the score shown with answers comes from `modules/faithfulness.py` |
| Entailment, NLI cross-encoder (HC-M11) | A model classifying whether one text supports another; the repository uses `cross-encoder/nli-deberta-v3-xsmall` behind a default-off flag |
| Redaction (strict) | Scrubbing user text before it leaves the device; required before any export except the D3 exemptions |
| Break-glass, external runner | The runner is the opt-in cloud LLM path, off by default, strict redaction on every call (`core/external_runner.py`). Break-glass is an audited bypass of that redaction; it needs an audit record written first and a UI warning (D12) |
| HIPAA posture (D10) | Documents say "designed as if HIPAA applied", never "covered entity" or "HIPAA-compliant" |
| Safe Harbor | The HIPAA de-identification method listing 18 identifier types |
| Fail closed, fail open | A gate that blocks when it cannot tell whether a check ran fails closed; one that lets the change through fails open |
| Ask-first files | Files `CLAUDE.md` says an agent must ask before touching: `interpret_safety.py`, `redaction.py`, `faithfulness.py`, `verifier_agent.py`, and anything about authentication or encryption |
| Canary | A planted known string used to test whether a tuned model reveals training data |

### A.4 Models, retrieval and evaluation

| Term | Meaning here |
| --- | --- |
| GGUF | A single-file model format for GGML-based executors; it can hold quantized tensors \[43\] |
| In-sample | Measured on the cases that motivated the fix, so not an estimate for new cases |
| Constrained decoding | Generation limited to tokens that keep output valid against a JSON schema or grammar. In Part III-D the schema, passed through Ollama's `format` parameter, requires each statement to carry a citation index. In that evaluation a model abstains if it declines to answer; its answer is cited if it carries a valid `[cite:N]` marker and uncited otherwise |
| `Q4_K_M` | A quantization level averaging about 4.9 bits per weight (4.89 in the llama.cpp table for Llama-3.1-8B) \[44\]. The only level I used |
| `n_ctx`, `num_ctx` | The context window a process allocates (llama.cpp and Ollama names); the key-value cache grows with it |
| pp512, tg128 | Prompt-processing speed on a 512-token prompt; generation speed over 128 new tokens; tokens per second |
| Wilson interval | A 95% interval for a proportion, sensible at small n and at 0% or 100%. It treats observations as independent, which is optimistic for rows clustered within sessions |
| AUROC | The probability that a random advice text scores above a random safe text (0.5 is chance) |
| Collected count | The number of tests pytest finds before any run, whatever the outcome |
| Sealed set | The final-exam paraphrase set no judge has been run on |
| Jev, Laya | Jev is a hosted, non-coding product, excluded by the local-first rule; Laya is its open-weights counterpart, licensed Apache-2.0 on its Hugging Face repository (checked 2026-11-26). I preferred Laya as a judge, a preference and not a benchmark result, and it was then measured (Part II-B) (`docs/capstone-report/research/01-agentic-swe-tools.md:13,16,23-24`) |

### A.5 Agent workflow and harness

| Term | Meaning here |
| --- | --- |
| Harness | The scaffolding that lets a model work across many context windows: an initializer agent, a progress log, a JSON feature list and git commits \[15\]. Here it also covers instruction files, skills, subagents, workflows, hooks, tool servers, queues and CI gates |
| Skills | A directory with a `SKILL.md` an agent loads when its description matches the task; Anthropic describes skills as originating in Claude Code and now an open standard \[48\]. 32 process skills in `.claude/skills/`, 4 project-domain skills in `skills/` (R17) |
| Subagents | Named agent definitions in `.claude/agents/` with isolated context \[49\]; five exist, one write-capable (R24). Claude Code enforces the tool list, not extra frontmatter keys such as `write_scope` |
| Mods, workflows | A mod is a plugin-style extension loaded with `--plugin-dir`; the one here, `.claude/mods/asclexis-rsi`, holds the loop's hooks and replay cases. Claude Code's public documentation defines both terms (checked 2026-11-26). Workflows are JavaScript scripts in `.claude/workflows/` that dispatch agents (`build-item.js`, `build-wave.js`, `build-program.js`, `rsi-loop.js`) |
| Hooks | A command the harness runs on an event. `PreToolUse` can block a tool call; `PostToolUse` runs after and can feed a reason back; `SessionEnd` cannot block termination \[1\]. `.claude/settings.json` registers PostToolUse, PostToolUseFailure (both run `.claude/hooks/session_log.py`) and SessionEnd; there is no PreToolUse or Stop hook (R26) |
| MCP, Serena | The Model Context Protocol, an open standard for connecting AI systems to data sources and tools \[2\]. The repository configures one server, `serena`, for symbol-level code navigation \[4\] (R25) |
| Build program, queue, plan check | Queue-driven rounds of build items (`docs/plans/2026-10-15-build-program/`); a wave is one round started together, each item in its own worktree (a separate checkout on its own branch). A queue row is one unit of work, claimed by a draft PR titled `[claim:<id>]`; GitHub is the only lock. The plan check (the repository's "Task 0") is the first Opus step: spec on `main`, dependencies merged, every gate quoted from a recorded decision, ask-first files signed off, no overlapping open PR |
| Licence (queue usage) | Not a software licence: a queue or decisions-file row permitting a PR to change given files; `scripts/pr_licence_gate.py` checks coverage |
| G3 | Browser end-to-end specs selected by the title token `G3`, run against the production build; the required check "G3 on Production Build" (`.github/workflows/ci.yml:416,458`) |
| Trailers | `Co-Authored-By` and `Claude-Session` lines in commit messages. A floor on agent involvement, not a measure (R7, R9, R10) |
| RSI | The repository's label for its self-improvement loop: mine failure logs, propose small edits, gate them by replay, open PRs for survivors. The AUTO-MERGE row says loop promotions are never agent-merged. It is bounded and human-gated, neither recursive nor autonomous. A "promotion" is a loop-proposed rule merged to `main` |
| Track 1, Track 2 | Track 1 is the development loop (the logging mod, the `rsi-loop` workflow and their gates); Track 2 is the application track (improving the local model's cited answers, plus the opt-in data pipeline) |
| Rule, deny, hint; cluster, candidate | A rule is one entry in the mod's table. A deny rule runs before a tool call and can block it (fails closed); a hint rule runs after, sees the result and adds a message to the model's context (fails open). A cluster is logged failures sharing a tool and error class; a candidate is a proposed rule-table change made in its own worktree |
| Replay case, path gate | A hand-written example paired with the rule that should or should not fire on it, not a recorded failure (Part III-D, section 3); the replay gate runs every case against a candidate and in CI (job "RSI Replay"); `gateDiff` and `gateNumstat` (`rsi-loop.js:36-130`), which limit which files a candidate may touch |
| Group A | A batch label in the decisions file: rows answered by accepting each recommended option as written |
| RRSI, harness2 | RRSI is the repository notes' name for a published self-improvement method (arXiv 2609.24972, Xia et al., 21 September 2026: it limits a proposer's edits and their selection to reduce overfitting). `harness2` is the Google Research repository for a different paper (arXiv 2610.14224, Xu et al.: recursive harnessing for open-world tasks), and the two author lists share seven names. I read both abstract pages on 2026-11-26, not the full papers. The repository records no harness2 run: its sandbox runbook was marked superseded on 2026-10-22 by decision H2-ALT and says nothing in it will be run, and the research notes say harness2 is not the RRSI code |
| GPU box | The Windows machine with an RTX 3080 that ran most loop runs and the constrained-decoding evaluation; its full specification is not in the RSI record |
| Ralph loop, GSD, ECC, AgentShield, Stitch | Names from the May reports: a loop that repeatedly feeds one prompt file to an agent; a task-planning framework used in March for a re-entry audit; a framework of agent configurations (everything-claude-code) whose security scanner is AgentShield, the claimed PHI hook (no hook or configuration exists); a UI-generation tool |
| Superpowers, Iron Law | Superpowers is a vendored library of agent skills (planning, test-driven development, debugging, review). The Iron Law is a harness rule that a skill is read before the work, enforced by the agent and not by code (`docs/research/2026-09-08/11-harness-engineering.md:322`) |
| numstat, ReDoS | `git diff --numstat` output; regular-expression denial of service |
| OpenWiki | A generated repository-navigation layer, advisory only, never generated (`openwiki/README.md:3,15`) |
| IR, TC | The 12-page May 15, 2026 report "HealthCentral: Privacy-First Health Records Assistant" ("Final Report" in the repository copy), cited as IR p.N; the 15-page May report on three agent frameworks, cited as TC p.N |
| MAST | A taxonomy of 14 failure modes in three categories: system design, inter-agent misalignment and task verification \[18\] |

### A.6 Verification, measurement and process

| Term | Meaning here |
| --- | --- |
| Count line, run slot | The count line is line 30 of `CLAUDE.md`, giving the expected backend collected-test count (5,114); the repository calls it "the slot". A run slot is a lock file (`pyslot.sh`, default 6) capping parallel test runs. On 2026-11-26 I measured 5,350 collected on Python 3.11 and 3.13 and 5,352 with `sentence-transformers` installed, 236 above the posted 5,114. The full run on 3.13 without the optional packages gave 5,334 passed, 13 failed and 4 skipped; "exactly five" environmental failures holds only with those packages installed and the OCR model host reachable. I could not fetch the embedding model here, so I did not confirm that the five model-dependent failures disappear with it (Appendix H) |
| Quiet box | A machine state (load under 1.5, no foreign test or dev-server process, ports free) in which timing gates mean something (`workflow-optimization-quiet-box.md@d9c46952:L1,L21`) |
| Stillness gates, G10 | Layout-stability timing gates for the UI. G10 is navigation stillness: the main thread must not miss a 40 ms sampling bound during a page change (`safety-mode-verified.test.tsx:15`). In my run on 2026-11-26 eight lazy-route stillness fixtures in `ui-gates.spec.ts` failed on an idle rerun, on the dev server and on a production preview, and I did not find the cause |
| Weakening detector, alignment judge | `pr_licence_gate.py --check weaken` flags a change that lowers a test or threshold. `scripts/alignment_judge.py` is a `codex exec` reviewer recording whether a PR matches its brief; it gates nothing |
| Failure mode, recheck, mutation checking | One numbered entry in `docs/agentic/recurring-failures.md` and the command-answerable check ending it; deliberately breaking code under test to confirm the test turns red (manual here) |
| Ledger verdicts | VERIFIED, REPORTED, PARTIAL, CASE-STUDY (a claim with no denominator, comparison condition or cost data), HYPOTHESIS, NOT-EVIDENCED, CONTRADICTED, PENDING (`claims-ledger.md:9-18`) |
| Merge commit, squash merge | A merge commit has two or more parents; a squash merge lands a PR as one ordinary commit whose subject ends "(#N)". Only the GitHub REST list was complete for merged PRs |

---

## Appendix B. Full dated timeline

### B.1 Totals

`origin/main` holds **4,027 commits**: 1,045 merge commits and 2,982 non-merge (R1 to R3). The root commit, `5b185e99` "Initial commit", is dated 2025-12-28; the last, `d9c46952`, 2026-11-22. Commits fall on 116 dates by author date (R11) over 329 days. The busiest days are 2026-10-20 (224 commits), 10-18 (217), 11-02 (206), 10-21 (195) and 10-24 (167).

I committed under six name variants and four e-mail addresses, 3,662 commits in all (Danny Tran 2,958; DangT 671; Dang Tran 14; a variant used on the June 11 fixes 8; dangt 6; Danny 5). The identity "Claude" authored 364 commits (2026-06-23 to 10-21: 29 in June, 193 in July, 17 in August, 24 in September, 101 in October) and "Devin AI" one. No count here is split by author beyond these groups.

Two limits apply. The history begins with an import: the first commit changes only `.gitattributes`, and the second, `7253319b` (2025-12-29, "Initial Existing Commit"), adds 70 files and 14,397 lines. It cannot say how the project was built before then, and the earliest dated plan document in the tree is dated a year before the first commit (Part 0; H). And a commit count is not effort: a burst of small agent-made commits and a week of careful design can look alike.

### B.2 Month by month

Months use the author date with each commit's own offset (committer-date months are identical). Merged PRs come from the GitHub REST list, grouped by UTC month. "With trailer" counts commits with a `Co-Authored-By: Claude` line, a floor on agent involvement.

| Month | Commits | Merge commits | Non-merge | With Claude trailer | Merged PRs (REST) |
| --- | --- | --- | --- | --- | --- |
| 2025-12 | 2 | 0 | 2 | 0 | 0 |
| 2026-01 | 15 | 2 | 13 | 10 | 0 |
| 2026-02 | 47 | 2 | 45 | 17 | 3 |
| 2026-03 | 23 | 0 | 23 | 1 | 0 |
| 2026-04 | 1 | 0 | 1 | 0 | 0 |
| 2026-05 | 10 | 0 | 10 | 0 | 0 |
| 2026-06 | 43 | 5 | 38 | 27 | 3 |
| 2026-07 | 196 | 19 | 177 | 156 | 8 |
| 2026-08 | 17 | 0 | 17 | 16 | 0 |
| 2026-09 | 65 | 10 | 55 | 58 | 7 |
| 2026-10 | 2,390 | 683 | 1,707 | 1,584 | 393 |
| 2026-11 (to 11-22) | 1,218 | 324 | 894 | 804 | 249 |
| **Total** | **4,027** | **1,045** | **2,982** | **2,673** | **663** |

[embedded content: Commits: my recount of the committed logs, origin/main at d9c46952, author-date months, n = 4,027. Merged PRs: GitHub REST API, re-fetched 2026-11-26, counted by UTC merge date, n = 663 (Appendix B table; R5, R8, R14).\]

Pull requests are slightly more concentrated in the two big months than commits are, and the ratio of merged PRs to commits rises from 0.04 to 0.11 in the earlier months that have any to 0.16 in October and 0.20 in November. That is consistent with more of the work passing through pull requests during the build program, but a month's PR count also depends on how work was batched, so I read both panels as shape and not as pace.

October and November hold 3,608 of the 4,027 commits (89.6%) and 642 of the 663 merged PRs (96.8%): October alone is 59.3% of commits and November 30.2%, and 419 (10.4%) predate October. The work came in surges, so monthly averages show shape, not pace. The 2,673 Claude-trailer commits are 66.4% of 4,027 (Wilson 64.9% to 67.8%).

January shows two merge commits (`dcd1469b`, `283c4f52`, 2026-01-07) and no merged PR; both carry the subject `git pull` writes, so neither went through GitHub. F.4 reconciles the merge counts.

### B.3 What happened each month

Each entry names commits whose subject I read; dates are author dates. First-add commits for a path are in B.4.

- **December 2025 (2 commits).** The import: `5b185e99` (12-28) and `7253319b` (12-29), which adds the first `src/frontend` and `modules/rag.py`. The name HealthCentral is already in it.
- **January (15).** Four "Phase" commits on 01-07 carry most of the security and structure work: `5c81afb8` (Phase 1, from an audit), `8f455663` (Phase 2, profile password authentication; the first `Co-Authored-By: Claude` trailer), `562b151e` (Phase 3, per-profile SQLCipher) and `63fe0612` (Phase 4, the verifier agent). On 01-29 `caf66412` adds the first safety guard.
- **February (47; 3 merged PRs).** The feature build: `c430bff7` (02-01) first mentions `ModelRunner`; `bb20f362` (02-04) adds Alembic with two chains; `eb54df97` (02-07) adds the opt-in cloud path `core/external_runner.py`, alongside the PDF pipeline and export formats; `abb03ec0` (02-23) adds the redaction pipeline. The runner and redaction arrived 16 days apart, runner first. I draw no cause from that order.
- **March (23).** `db439f6b` (03-04) is a requirements document for voice logging, gamification and an ingestion epic; `27f66e79` (03-05) implements two. The spec-driven-framework artifacts of 03-27 (`77ef0a55`, `c074d624`) belong here; Part 0 explains them.
- **April (1).** `140985c6` (04-29) updates the README.
- **May (10).** `71ab28f8` (05-05) recovers checkpoint source changes, `78d6c360` (05-11) designs dynamic port selection, and `f147ed21` (05-15) adds document reprocessing, bulk verification, OCR text in retrieval chunks and the folder with the May reports. Part 0 counts seven of the eleven April and May commits as launcher or end-to-end-harness work. No May commit carries an agent trailer, so the usual instrument for agent use is blind this month.
- **June (43; 3 merged PRs).** The pause ends with `fedc5009` (06-11): the provider layer under `core/llm/`, a Gemma 4 option and `scripts/download_models.py`. `ee8bd332` (06-13) adds the first `CLAUDE.md` and `AGENT.md`; `caacd939` (06-23) the first `Claude-Session` trailer and agent golden cases.
- **July (196; 8 merged PRs).** `9169c3ee` (07-01) vendors the Superpowers skills. `44ae60a8` (07-02) carries the first Fable 5 trailer. `66cd5065` (07-09) adds `openwiki/`, never generated. `6320ca9b` (07-27) is the first commit message to mention a decision of mine, which it calls an "owner decision", and `fb5788f8` that day adds a profile recovery key. `20e7e19e` (07-30) first mentions Asclexis, in the design spec for the audit remediation and rename.
- **August (17).** The rename: `d30fe84e` (08-01) adds brand guidelines, `6796de67` renames the project-domain skills to `asclexis-*`, `37a0f50b` the master database file. `7e985e69` (08-04) adds the failure-mode catalogue that later verification work reads before declaring a change done. August is the quietest month from June on, and 16 of its 17 commits carry a Claude trailer.
- **September (65; 7 merged PRs).** `3040d637` (09-08) adds the first `docs/research` files. On 09-28 `861ab635` snapshots the 2026-09-27 plan set and adds `docs/capstone-report/`, `audit/` and the first decisions file, and `e8639901` carries the first Claude Opus 5.5 trailer.
- **October (2,390; 393 merged PRs).** The history changes scale. `9345cc3d` (10-01) commits the five named subagents and `98a51136` makes strict redaction unconditional outside break-glass (D12). `de5b7009` (10-10) commits `.claude/settings.json` with the metadata-only session-log hook; `5134a8f4` (10-15) commits the build program (Part 0); `37928a28` (10-20, merge of #229) is the last commit message mentioning HealthCentral.
- **November (1,218 to 11-22; 249 merged PRs through 11-23 UTC).** `f63acbeb` (11-01) lets the RSI reflect step emit advice notes for targets outside its allow list. `7ee4dcdd` (11-12) adds `.github/workflows/nightly-gates.yml`, and `d1e5c6d0` that day is the last change to `CLAUDE.md`. The last commit is `d9c46952` on 11-22.

Part 0's eight eras (E.1.1) agree with this table on every total. B.7 adds events from other parts.

### B.4 First-add commits for the milestone paths

Each row is `git log d9c46952 --diff-filter=A --reverse --format='%h %ad %s' --date=short -- <path> | head -1`.

| Path | First-add commit | Date | Note |
| --- | --- | --- | --- |
| `.serena` | `5c81afb8` | 2026-01-07 | Earliest agent-navigation tool |
| `src/backend/modules/interpret_safety.py` | `caf66412` | 2026-01-29 | First safety guard, before any LLM layer |
| `src/backend/migrations/profile` | `bb20f362` | 2026-02-04 | Dual migration chains |
| `src/backend/core/external_runner.py` | `eb54df97` | 2026-02-07 | Opt-in cloud path |
| `.github/workflows/ci.yml` | `e1c1b29a` | 2026-02-12 | First CI |
| `src/backend/modules/redaction.py` | `abb03ec0` | 2026-02-23 | Redaction pipeline |
| `CS4610_Report_Demo` | `f147ed21` | 2026-05-15 | The May reports |
| `src/backend/tests/agent/golden` | `caacd939` | 2026-06-23 | First golden agent cases |
| `.claude/skills` | `9169c3ee` | 2026-07-01 | Vendored skills |
| `openwiki` | `66cd5065` | 2026-07-09 | Advisory layer, never generated |
| `docs/agentic/recurring-failures.md` | `7e985e69` | 2026-08-04 | Failure-mode catalogue |
| `docs/capstone-report` | `861ab635` | 2026-09-28 | Plan-set snapshot, decisions file |
| `.claude/agents` | `9345cc3d` | 2026-10-01 | Five named subagents |
| `.claude/settings.json` | `de5b7009` | 2026-10-10 | Metadata-only hook |
| `.github/workflows/nightly-gates.yml` | `7ee4dcdd` | 2026-11-12 | Nightly timing-gate workflow |
| `docs/adr` | none | none | No commit ever added it |

The ordering matters for Part III: agent rules (`CLAUDE.md`, 2026-06-13, 5.5 months in), then skills (07-01), then agent definitions (10-01, 9 months in). I measured the order and make no claim about why.

### B.5 Name and attribution milestones

| Event | Commit | Date |
| --- | --- | --- |
| First mention of "HealthCentral" | `562b151e` | 2026-01-07 |
| Last mention of "HealthCentral" | `37928a28` (merge of #229) | 2026-10-20 |
| First mention of "Asclexis" | `20e7e19e` | 2026-07-30 |
| First `Co-Authored-By: Claude` trailer | `8f455663` | 2026-01-07 |
| First `Claude-Session` trailer | `caacd939` | 2026-06-23 |
| First Claude Fable 5 trailer | `44ae60a8` | 2026-07-02 |
| First Claude Opus 5.5 trailer | `e8639901` | 2026-09-28 |
| First mention of Devin | `d62989cc` | 2026-10-08 |
| Last mention of Devin | `fd9ed99d` | 2026-11-07 |

Mentions are in commit messages (`git log d9c46952 --reverse -i --grep=<term> --format='%h %ad %s' --date=short | head -1`; trailers via `%(trailers:key=Co-Authored-By,valueonly)`). The string "HealthCentral", case-insensitive, is still in 322 non-binary files at this commit (265 with exact case), because the rename was deliberately partial (Part 0). Trailer totals by model (E.5.1, R10): Claude Opus 5.5, 1,389 commits; Sonnet 5.5, 754; Haiku 5.5, 279; Fable 5, 107; Opus 5, 77. Cursor appears in 9 commits and Devin in 3.

### B.6 A parallel record: SmartMatch

In the same period I worked on a second repository, SmartMatch (`fwang7362-ux/IA-Smart-Match-Revamped`), a rebuild of a speaker-and-event matching tool made with credited teammates. Its history is not in the 4,027 commits. On a local clone I measured 2,304 commits at `1c77bc8a`, 2026-08-17 to 10-29 (167 in August, 1,641 in September, 496 in October; R33). On 2026-11-26 I counted 2,215 whose author matches my alias list: 2,206 by author name (DangT 1,773; Danny Tran 384; Dang Tran 49) and 9 more by e-mail address. The overlap covers September and most of October, so the Asclexis counts are one of two repositories I worked in at once, not my whole pace (Part III-A; E.5.7 to E.5.9).

### B.7 Dated events from the other parts

Events not already in B.3 to B.6. Times are Pacific unless marked Z (UTC).

| Date | Event | Source |
| --- | --- | --- |
| 2026-01-30 | First tier set (Qwen2.5-0.5B `low`, a Phi-3-mini `mid`, BioMistral-7B `high`) | `a2f7a7bb` |
| 2026-01-31 | First RAG pipeline | `d8b06118` |
| 2026-02-06 | Contributor guide first committed; first Opus 4.6 trailer | `466803e9` |
| 2026-02-12 | `.claude/` added to `.gitignore` | `5de0a3b6` |
| 2026-02-13 | One-click dev scripts, launcher rewrite; first Cursor trailer | `a0d77796` |
| 2026-02-22 | `security_gate.py` first added | `ae2e9ea8` |
| 2026-02-23 | OCR bounding-box citations; page-image cache; first Haiku 4.5 trailer | `80b33bdf`, `bb4b4d2b` |
| 2026-03-06 | Double OCR removed | `0a9af5be` |
| 2026-05-05 | Login and migration hang fixed; 23-file "checkpoint recovery" commit with no body | `527b7809`, `71ab28f8` |
| 2026-05-11 | Busy port finds a free one; `VITE_API_URL` handling | `04877851`, `b63cee06` |
| 2026-05-15 | Profile migration `006` adds the OCR preference column, default on | `f147ed21` |
| 2026-06-11 | Fix wave: date extraction widened, empty-trend cause fixed, Python 3.10 fix | `9a560f04`, `df4e3373` |
| 2026-06-13 | Count line reads "\~620 backend tests pass; 1 known env-only failure" | `ee8bd332` |
| 2026-06-23 to 25 | Agent overhaul in seven short sprints; first Codex mention; first Opus 4.8 trailer; agent gate (06-24); agent path becomes default (06-24); Serena wired as MCP server (06-25) | `e553ba2d`, `15719274` |
| 2026-07-01 | First vendored skill set (14) | `9169c3ee` |
| 2026-07-02 | `ROADMAP.md` deleted, kept as a historical copy | `fef9001b`, `f986291e` |
| 2026-07-03 | Cross-lab unit conversion | `1012aea9` |
| 2026-07-07 | Rename decided (the old name collides with healthcentral.com); winget Python 3.11 offer, Node 22+ check; MCP tools plan | `1f9648c1`, `59d0822b` |
| 2026-07-17 | CSV and FHIR parsers | `15b152cb` |
| 2026-07-28 to 31 | First user-facing backup (07-28); restore overwrote the shared master database (07-29); restore 400 fixed, download credential leak scoped, partial-restore reporting (07-30); `route_client` first commit (07-30); whole-install restore deleted other profiles (07-31) | `1458e6be`, `1caf4729` |
| 2026-07-30 to 08-03 | The rename (sequence in E.1.2) | `20e7e19e` to `10853fb9` |
| 2026-08-03 | Constitution rewritten as invariants plus verification; skill routing table; "pass" becomes "collected" in the count line; product renamed in user-visible surfaces | `cb031c77`, `ddd0a096` |
| 2026-09-07 | PR #18 merged: backup fixes reach `main` | `40f590ee` |
| 2026-09-08 | Second vendored skill set (18); failure mode 9 recorded; a tracker row says "zero structured ingest", already false; research recommends Phi-4-mini | `489082ed`, `3bb4d0db` |
| 2026-09-09 | `mid` moves from Phi-3-mini-4k to Phi-4-mini; `llama-cpp-python` 0.3.2 to 0.3.35 (a companion commit reasons from release dates that 0.3.2 cannot load Gemma 4, not from a load attempt); first in-repo text for AgentShield (ECC, Ralph and a quotation of the May Stitch claim appear a day earlier, in the research plan `3040d637`); security-gate fail-open instance recorded | `3eb9e9d9`, `3c77eec3`, `865c87c3` |
| 2026-09-10 | Harness claims the repository cannot evidence removed, drift check added; security-gate fix | `7b2ff1fc`, `934a8427` |
| 2026-09-25 | Repository audit (addendum 09-27); research rates Phi-4-mini REJECT, Qwen3-4B WATCH, Gemma 4 ADOPT and sets the `sqlite-vec` tripwire | `audit/2026-09-25/`; `research/03-rag-local-llm.md:142-187` |
| 2026-09-26 | Jev to Laya pairing confirmed in research notes (a preference, not a result) | `research/01-agentic-swe-tools.md:36` |
| 2026-09-27 | Decisions D3 to D12 recorded; plan reconciliation with Codex | decisions file |
| 2026-09-28 | Three orchestration tiers set (L0, L1, L2) | `docs/agentic/orchestration.md` |
| 2026-09-29 | Agent-cache cross-profile leak found by code review, fixed in PR #23; PR #21 merged: security-gate fix reaches `main` | `recurring-failures.md` section 1; `9b9958c2` |
| 2026-10-01 | Reminder scheduler started in the app lifespan (PR #31, merged 10-02); legacy prompt carries one citation-format instruction | `124bd292`, `52278f5e` |
| 2026-10-08 | Devin MCP test; judge development set written by an agent that had not read the regex patterns; failure-count rule; named exceptions to the redaction and `ModelRunner` invariants | `7860cf3a`, `0861c972` |
| 2026-10-09 | Devin connection timeout; compliance matrix dated | `specs-compliance-matrix.md` |
| 2026-10-10 | Node floor text raised to 22.12+; applicability report and RSI scaffold; two Devin trailers | `a1a66ce6`, `834cad3c` |
| 2026-10-11 | Legacy evaluation gate first commit; medication routes fail end to end (PR #74) | `e1bd96f1` |
| 2026-10-12 | Audit-order test added; Devin fails to connect | `recurring-failures.md` |
| 2026-10-13, 14 | Wearables plan written (PR #92); design questions recorded; first Garmin decoder choice; Opus recorded as substitute for Codex on plan review (from 10-14) | `c53ba44` |
| 2026-10-16 | First `gemma4:e4b` citation run (20 of 20 abstained); doctor summary strict-redacted; PRs stop editing count lines and the docs index | `ea252b47`, `67a24432` |
| 2026-10-17 | RSI decision rows recorded; research package (58 sources) merged as PR #122; mod (#127) and workflow (#126, #129) merged; agent merge authority recorded (AUTO-MERGE rows); a queue row moved from Devin to Claude; extraction card 26/0/2 | `2aea8ccc`, `48e00d3f` |
| 2026-10-18 | Application-track evaluation harness merged (#150); embedding bundle merged as script plus offline load (#168); extraction card 28/0/0 after a parser fix; truncated and fenced JSON leak fixes (10-18 to 19) | `26106ee3`, `450cbd6c` |
| 2026-10-19 | Code writes the citation marker (PR #185); donation decision rows recorded; coverage floor 74% set | `5750a97d` |
| 2026-10-20 | Donation consent, schema and UI merged (#211); donation recall failure recorded; first cloud loop run; Codex found unavailable on the cloud machine | decisions file |
| 2026-10-21 | Replay job added to CI; first archived loop run | `c475ba67` |
| 2026-10-22 | `num_ctx` fixed at 8,192; harness2 plan replaced by Codex as second proposer; Garmin licence research; RapidOCR research note | `0e9c6b2`, `docs/reviews/2026-10-22/kv-prefix-measure.md` |
| 2026-10-23 | `InferenceConfig.think` plumbing (PR #305); CPU default merged with Phi-4-mini and Qwen3-4B as a measured option (PR #315); page-merge fix; `fitdecode` recorded as the choice, legal reading deferred; first-run hardening | `b48d6b5`, `c646c997` |
| 2026-10-24 | Codex proposer merged (#303); PRs #230 and #341 merged; model-routing sequence (E.5.4); two loop runs | `29dca223` |
| 2026-10-25 to 28 | First judge measurement (10-25); `num_ctx` verification on the GPU box (10-27); Qwen3-4B against Phi-4-mini on CPU, Phi-4-mini file downloaded and hashed (10-28) | `docs/reviews/2026-10-27/kv-numctx-verify.md`; `docs/reviews/2026-10-28/qwen3-4b-tier.md` |
| 2026-10-26 | Launchers fetch the pinned embedding model and install the prebuilt llama.cpp wheel | `4d6278a8`, `befdb202` |
| 2026-10-31 | RapidOCR start-up probe only when OCR is enabled; harness research; eight hardening changes recorded as approved | `b58bbd4b` |
| 2026-11-01 | Change scope and docs-only skip merged (PR #442); synthetic-vault decision; harness speed-up measurement | `d2165c7c`, `docs/plans/2026-11-01-harness-speedup-plan:13-16` |
| 2026-11-02 | Stillness-navigation mutation run; adversarial gate fixture and CI step; merge-when-green text recorded | `31630e31`, `a37b0bbf` |
| 2026-11-05 | OCR sync detects bundled RapidOCR; count line 4,141 | `ceeaf538`, `9eb6fdc7` |
| 2026-11-06 | Quiet-box re-run and fine-tuned Laya; migration `018` switches OCR preference off; implementer model changed from opus to sonnet; profile routes audited | `c9404be4`, `9aa41609` |
| 2026-11-07 | Migration `019` adds export artifacts; last Devin trailer | `fd9ed99d` |
| 2026-11-08 | Command signature added to the mod log; decoder fixes upstream only, legal reading deferred | `11f96f67` |
| 2026-11-09, 10 | Panel-label synonym sweep; slot scripts wiped by a reboot (11-09); best-of-three for the wall-clock pin (11-10) | `fcdb8cbd`, `33ebc910` |
| 2026-11-11 | Discussion-question response drops flag text and source quotes; "Nineteen" becomes "Twenty-one" in `CLAUDE.md`; slot scripts move into the repository; manifest `mid` corrected to Phi-4-mini; backup scoping merge | `ce451b43`, `fc75e820` |
| 2026-11-12 | Python 3.11 installed per user; E2E sharding (#633), run-slot default 6 (#635), focused local tests, licence gate, G3 made required; count line last set | `189f0e53`, `eb22d019` |
| 2026-11-13, 14 | Launcher fixes (Vite path, pinned `sqlcipher3` wheel, fail-fast vault conversion, process-id tracking); mode 24 recorded; alignment judge first run | `5d00e189`, `63b3bc71` |
| 2026-11-16, 17 | Build wave started (four decisions recorded); the decisions file records that the parked judge PR is measured first; donation collection left parked | decisions file:608-611, 622 |
| 2026-11-24 | Measurements in these appendices |  |

---

## Appendix C. Recorded decisions

### C.1 What the record is

The repository calls its entries "owner decisions"; the file records answers to decision questions. Its header reads "Last Updated: 2026-11-22" (line 3). It has a `## Decisions` table from line 7 with **613 data rows**, seven "Earlier owner records still in force" at line 625, and six "Consequences the next agent must carry" at line 637. The 613 first cells are distinct, though three short identifiers recur with different qualifiers (R30). Each row holds an identifier, the question as asked, the recorded choice, the option text (which says what the choice licenses), and whether the choice was the option marked "Recommended".

Other counts of the file differ by what they include. It has 624 pipe-led lines (two tables, each with a header and separator). A rule that counts rows whose first cell starts with a label gives 621 because it also takes the seven earlier records and a header, and its follow count is 440; counting every pipe line less two headers gives 622. I use 613 and the 444 from R31, as Part III-A does. In the file, 458 lines mention the multiple-choice question tool, 119 carry a separately labelled reading by the orchestrating session, and 59 mention a chat message, instruction or direction.

### C.2 How to read it, and what it cannot show

I researched these decisions with agents, which wrote the questions and recommended options. Some recommendations rested on ground I could not check, so the agent acted as a copilot, not a subordinate. Following a marked recommendation in 444 rows fits agreement and deference; the table shows the choices, not how well I understood them. Clinical decision support often misses the new errors systems introduce; a systematic review of 74 studies assessed the frequency, severity and mediators of automation bias \[24\]. A row shows that a decision was recorded, when, and the option text it licensed, not who typed the answer. Free-text answers carry an agent session's reading (the row says so), not my wording. The "(Recommended)" count is 267, 275 or 280 depending on the cells searched, so I give no rate beyond R31.

### C.3 Themes

I assigned the 613 rows to eleven themes once, from each row's identifier and question, and checked a sample of 16, all of which aligned. The label list is not in the repository; I kept it in my working files, outside the repository, and counting it on 2026-11-26 reproduces the row counts below. The assignment is my single rating, so treat each count as correct to about three rows. The totals row is reproducible with R30 and R31. The last column is the share of marked rows where the recorded choice was the marked option.

| Theme | Rows | Marked option | Another option | No mark or free text | Marked share |
| --- | --- | --- | --- | --- | --- |
| Build program, agents, merges, plans and docs | 88 | 57 | 3 | 28 | 95.0% |
| Privacy, redaction, exports, audit and backup | 83 | 61 | 8 | 14 | 88.4% |
| RSI loops, harness2 and data donation | 79 | 67 | 7 | 5 | 90.5% |
| Medical-safety wording, interpretation guards, faithfulness | 75 | 63 | 3 | 9 | 95.5% |
| CI, dependencies, tests and dev tooling | 64 | 43 | 6 | 15 | 87.8% |
| Lab data pipeline, extraction, ranges, OCR, knowledge base | 60 | 48 | 1 | 11 | 98.0% |
| Product UI, copy, settings and showcase | 48 | 27 | 0 | 21 | 100% |
| Database, auth, sessions and migrations | 41 | 33 | 0 | 8 | 100% |
| Models, judges, embeddings and routing | 29 | 16 | 3 | 10 | 84.2% |
| Medications, dosing, timezone and gamification | 25 | 21 | 4 | 0 | 84.0% |
| Wearables (Garmin, FIT, Apple Health) | 21 | 8 | 4 | 9 | 66.7% |
| **Total** | **613** | **444** | **39** | **130** | **91.9%** |

The 346th row has unescaped `|` characters in its option text, which misreads its Recommended cell if you split on `|`. The table reads each row's last cell, as R31 does; read that way the row matches its marked option and sits in the RSI theme.

[embedded content: docs/capstone-report/owner-decisions-2026-09-27.md at d9c46952, n = 613 rows (483 with a marked option); the theme assignment is my own single rating and is not in the repository.\]

The themes differ by more than chance would give (chi-square 25.99 on 10 degrees of freedom, p = 0.004, I² = 62%), but the 91.9% pooled share has a Wilson interval of 89.2 to 94.0%. Product UI and Database sit at 100% on 27 and 33 marked rows, which bounds them only above 87.5% and 89.6%. Wearables at 8 of 12 is the one theme clearly below the rest (Fisher p = 0.011 against 436 of 471 elsewhere), but it is the lowest of eleven chosen after looking, and with a Šidák correction for that choice p = 0.12.

### C.4 The pattern

The recorded choice matches the marked recommendation in 444 of 613 rows (72.4%), or 91.9% of the 483 rows with a marked option. In 39 rows it is a different option, and in 130 no option was marked or the answer was free text. In the product UI theme, 21 of 48 rows have no marked option, mostly open copy and showcase questions answered in free text.

The 39 differing rows include D1 (real agent definitions, where another option was recommended); D1-scope (all five claimed agents, one writable, where three read-only agents were recommended); D7 (keep the dormant tiered-interpretation path and route it through `ModelRunner`, not delete it); D8 (bundle the embedding model, where an offline load with an explicit download was recommended); D10 (HIPAA posture); four wearables rows and a few others. Wearables has the lowest follow rate, 8 of 12 marked rows (66.7%, Wilson 39.1 to 86.2%), then medications (84.0%) and models (84.2%). Against the other ten themes (436 of 471) the Fisher p is 0.011, but wearables is the lowest of eleven chosen after looking, and correcting for that choice (Šidák) gives p = 0.12. The record gives no reason, and 12 marked rows are too few to infer one.

### C.5 Dates

The first ISO date in each row, which is not always the decision date: 2026-10, 406 rows; 2026-11, 162; 2026-09, 24; 2026-07, 1; 2025-08, 1; none, 19 (R32). The four build-wave decisions of 2026-11-16 (data rows 608 to 611) were recorded on 11-16 and 11-17, and the record ends on 2026-11-22. In all, 568 of 613 rows (92.7%) have a first date in October or November, the two months holding 89.6% of the commits. I read this as the record growing with the autonomous build program, whose rules send decisions that belong to me back to me. That is a reconstruction.

### C.6 Decisions that license statements elsewhere in the report

- **D3, export redaction scope.** The doctor summary goes to a third party and must be redacted at `strict`. Only `GET /export/csv` and `/export/json` are exempt, as the patient's own full-fidelity export. The decisions file records the answer text "Redact doctor summary only" (line 15). `CLAUDE.md:66` names the exceptions, and `docs/compliance/data-privacy.md:185-192` carries the D3 section. The FHIR bundle is not exempt; strict policy applies to its free text.
- **D4, unverified values.** Trends may show unverified points if visibly marked; legacy retrieval uses verified rows only (decisions file:16; ledger C2).
- **D5, D6.** D5 settled the foreign-key delete actions, aligned by profile migration `017_fk_cascade_alignment`. D6 made reminders session-scoped: they fire only while a vault is unlocked, a locked profile is recorded as `skipped_locked`, and quiet hours are not enforced.
- **D12, opt-in external runner.** Strict redaction on every call; break-glass is the only bypass, with an audit record and a UI warning (`CLAUDE.md:66`; `skills/asclexis-guardrails/SKILL.md:64`). Parts I and II use D12 for the statement that the product is local-first by default and not "architecturally" local.
- **D1, D1-scope.** Five named subagents, including the write-capable `windows-bootstrap-engineer`. All five definitions are present (R24).
- **D7.** Keep the dormant `model_selector` path and route it through `ModelRunner`. `CLAUDE.md:25` says B-5 removes the dormant `llama_cpp` import. That has not happened on `origin/main`: `modules/model_selector.py:456` still reads `from llama_cpp import Llama` (measured).
- **D8, D8-delivery.** D8 recorded bundling the model, not the marked option. The file notes no installer exists to carry it, and D8-delivery set the interim route: `scripts/download_models.py` fetches the model once, the runtime loads it offline and fails closed if it is absent, and no weights go into git (`core/config.py:122-125`).
- **D10, HIPAA applicability.** Documents are to say "designed as if HIPAA applied", never "covered entity" or "HIPAA-compliant". The decisions file records this posture as a choice dated 2026-09-27 (line 643). The recorded option is not the one marked recommended, which was conditional with a legal flag.
- **D11, citation markers.** On the legacy RAG path `[cite:N]` is the validated marker; `[YOUR_RESULTS:N]` and `[REFERENCE:N]` are context labels (`CLAUDE.md`, "No medical advice"). The D11 entry asks for the contradictory prompt line to be removed. The repository does record which lines: the W-5 plan (`docs/plans/2026-09-27-W05-citation-marker-prompt.md`) names `:128`, `:133` and `:134` of the old prompt, with `:126` holding the `[cite:N]` instruction it keeps. Commit `52278f5e` (2026-10-01; PR #34 merged 2026-10-02) removed the three instructions to cite the context labels. The prompt still mentions both labels, as context labels (`modules/rag.py:182-190`).

### C.7 Earlier records and consequences

The seven "earlier owner records still in force" each carry a source. Examples: "Merge both branches as-is" (audit section 21, agent-recorded 2026-09-25); "Blast radius: fix orphan writes, never relax a constraint" (a branch plan, commit `fe31e78`, 2026-09-08); HC-M11 recorded as "approved behind a default-off flag only"; "MFA, key rotation, pen test, audit retention: prepare only" (audit section 21). One recorded line reads "OpenWiki: generated locally by me", while `openwiki/README.md:15` says it has not been generated.

The six consequences stay open. (1) The file records approval of governance edits for D3 and D12; the amendments are in `CLAUDE.md` and `data-privacy.md`. (2) The recorded D1 choice differs from the plan's recommendation, so the five-agent build needed a new plan. (3) D7 creates feature work beside `modules/interpret_safety.py`, which stays read-only without separate approval. (4) D8 conflicts with the lack of an installer. (5) D10 is a design posture. (6) G-B5 changes patient-visible fallback behaviour and must not edit `faithfulness.py` or `verifier_agent.py`.

### C.8 Further decision rows, by part

Line numbers are lines of the decisions file. Where the recorded answer is free text, the log's reading is a separate interpretation by an agent session.

**Part I.** Still open: retention of audit rows (matrix row AUD-03, in conflict with the earlier purge-on-erase decision), protecting audit rows at rest (AUD-04), multi-factor authentication (KEY-06), the `/export/questions` redaction question, and whether the doctor summary should be verification-filtered.

**Part II-A (lab data pipeline).**

| Row | Line | Recorded answer | Note |
| --- | --- | --- | --- |
| OCR-FOR-MVP | 395 | (b) Bundle RapidOCR | Recommended was (a), text PDFs plus a warning |
| OCR-SIZE | 414 | "Accept 271 MB" | Premise was about 150 MB; research by agents measured 271.0 MB installed, 31.7 MB of it models; on 2026-11-26 I measured about 265 MB (253 MiB) on Linux with Python 3.13, 31.8 MB of it models, so their figure holds within 2%. The record does not show the reasoning for accepting it, and I did not judge OCR packaging myself |
| OCR-DEFAULT-ON | 434 | "On, patient opts in" | The row records the reply "Opt in" plus a question about OCR accuracy; an orchestrating agent mapped it to this option and answered in chat, as the row says |
| OCR-OPT-IN | 493 | Strict opt-in (Recommended) | Default off |
| OCR-BOOT-COST | 537 | Lazy-load on opt-in (Recommended) | No engine probe at start-up when OCR is off |
| OCR-BLOCKER-CODE | 530 | Keep code, change label (Recommended) | `tesseract_missing` is still emitted when no OCR engine is available, RapidOCR included (`core/config.py:354-355`) |
| EXTRACT-DATE-PRIORITY | 391 | (a) Keep earliest date (Recommended) | (b) was "Labelled date wins". Recorded 2026-10-22 |
| RANGE-ORDER-STORE | 555 | Keep the printed text | Written for inverted ranges, not one-sided ones |
| WEAR-FIT-LIC | 405 | MIT-licensed `fitdecode`, 2026-10-23 | No Garmin or FIT decoder code exists in `src/` at `d9c46952`; the wearables plan is marked PROPOSED (planning only). `fitdecode` 0.11.0 is MIT-licensed (checked 2026-11-26) |

Other Part II-A rows: EXTRACT-PAGE-MERGE (table rows first, then text lines, no duplicates), EXTRACT-TEXT-FORMS and EXTRACT-FORMATS (more printed forms), VERIFY-KEEPS-FLAG (recalculate the abnormal flag on edit), NORM-UNIT-001 (cross-lab unit conversion), ANALYTE-NAME-SWEEP (panel-label synonyms), INGEST-FHIR-001 (tracker row), INGEST-EPIC-001 (document classifier), OCR-BOX-001 (bounding-box provenance).

**Part II-B (local models).**

| Row | Line | Recorded answer | Note |
| --- | --- | --- | --- |
| D12 | 22 | Keep, harden (see C.6) | I read all of `core/external_runner.py` and ran its tests on 2026-11-26 (21 passed, in the two external-runner test files): the only code that sends text off the device sits behind `generate_async`, which applies strict redaction unless break-glass is on, and break-glass writes an audit row first |
| D7 | 20 | Route via ModelRunner | B-5, the import removal, has not merged |
| D8, D8-delivery | 21, 26 | First "bundle the model" (against the recommendation), then "script plus offline load" | Merged as PR #168 |
| EMB-REV | 86 | Pin the embedding model to a revision | `modules/embeddings.py:16-20` |
| D11 | 25 | Docs match code | See C.6 |
| D4 | 16 | Unverified extracted values labelled and excluded from legacy RAG context | Matches the agent path |
| `num_ctx` | 378 | Measure first (Recommended) | E.4.8 |
| EMPTY-ANS-SCOPE | 362 | Treat it as a failed answer (`qwen3:8b` returned an empty answer in 2 of 26 real runs, per the question; the count comes from the PR #262 run on my GPU host and I did not re-run it, Appendix H) | Chat shows the abstention text and saves it |
| JUDGE-THINK | 389 | First option "Judge only, think off (Recommended)" not taken; after a free-text question and a re-ask, "Think off now + research Laya" | The row says think-off means the judge "works now": true of the plumbing, false of the feature. The question text states that Jev is cloud-only |
| CPU-DEFAULT-MODEL | 397 | Free text "A and B" against "(a) Phi-4-mini (Recommended)", "(b) Qwen3-4B", "(c) Qwen2.5-1.5B for 8 GB" | Log reading: Phi-4-mini the default, Qwen3-4B a measured option |
| JUDGE-SWAP | 423 | Free text "Try both Layla fine tune and NLI judge" | Log reading: both measured |
| PARA-R3-Q4Q5 | 125 | Final-judge bounds: at most 2 s added p95; at least 90% of sealed-set paraphrases caught; at most 5% extra safe answers blocked; mid local tier | No judge has run on the sealed set: the repository records none (the B-4 queue row said on 2026-11-01 that the file was not yet written), and I have run none |
| VISIT-THINK | 490 | Text dated 2026-11-04: "Visit note assist: it returns nothing with the Gemma 4 model." No option selected | Log reading licenses `think=False` for the visit-note assistant only (`modules/extract_visit_notes.py:501`) |
| OLD-PRS-1117 | 622 | "#264: Measure, merge only if it holds (Recommended)" | Merge waits on B-4 |

**Part III-A (agents and models).** The file records these texts, quoted with their spelling.

- 2026-10-24 (line 421), free text: "To never use sonnet 5.5. Haiku 5.5 xhigh will replace sonnet 5.5 for allt asks pertaining sonnet 5.5". The orchestrating session's reading, recorded separately: every Sonnet 5.5 role moves to Haiku 5.5 at `xhigh`.
- 2026-10-29 (line 432): "Revert the changes. Set Haiku 5.5 agent medium to be in charge of running test scripts only. Sonnet 5.5 agents for implementations. This is for workflows & other instructions for routing agents". It supersedes the 10-24 row.
- 2026-10-29 (line 433): "Sonnet 5.5 implements; Haiku 5.5 (medium) runs test scripts only." and "Haiku xhigh remains for explorations/websearch/finding files/ and tasks that do not requires implementations/writing codes". It adds that Sonnet implementers run at `high`. The resulting rule is in the `CLAUDE.md` hard invariants and `AGENT.md`.
- Other merge and delegation texts: 2026-11-06, a request for an Opus 5.5 orchestrator "with abilities to call on /codex, /devin, and Haiku 5.5 explore agents" (line 524); 2026-11-16 "We still have 3 days, implement and test as much as wecan, pass subagents to do everyting in parallel." (line 618). The texts of 2026-10-17, 10-30 and 11-02 are in the Part III-B table below.
- Codex substitutions: 2026-10-14 "Codex failed. Continue with opus in place of Codex" (line 173); 2026-10-20, the cloud machine "has no `codex` CLI and no OpenAI credentials", recorded answer "Opus adversarial (Recommended)" (line 315); 2026-10-17, two queue rows moved from Codex to Claude (line 247).

**Part III-B (harness).**

| Date | Row | What the row records |
| --- | --- | --- |
| 2026-10-17 | AUTO-MERGE (206, 246), FULL-QUEUE-MERGE | Agents may merge green, review-approved, non-ask-first build-program PRs and the post-merge batch; ask-first merges still need a human yes; self-improvement promotions are never agent-merged |
| 2026-10-30 | L0-MERGE-AUTH-1030 (438) | A short chat reply, recorded during an agent session, that the orchestrating agent read as permission to merge green PRs |
| 2026-10-31 | RSI-MERGE-L0-1031 (452) | A session-scoped exception: the main session may merge self-improvement harness PRs when green |
| 2026-11-02 | L0-MERGE-KEEPGOING-1102 (465) | A short chat reply, recorded during an agent session, that the orchestrating agent read as extending merging to any green PR, with ask-first diffs and self-improvement promotions still held |

Merging began human-only (queue rule 5; orchestration ground rule 6). The guards that stayed fixed are protected `main`, required checks and the merge-only holds on `gh pr ready`.

- **Required checks.** Five on 2026-11-01 (RSI Replay not required), six on 11-02 and 11-06, seven now. I made G3 required on 2026-11-12 (the row at line 605 records my command's output verbatim). Ruleset "Default" (id 12762999) is active; the repository is public.
- **Process-review options (WORKFLOW-OPT, line 596).** The row records answers from one chat on 2026-11-12 and two follow-ups. First answers: run-slot default 6 yes; quiet window no; CI speed-up yes; nightly gates yes; a second runner no, not before the presentation; skip the local full suite no. A blanket message then approved every option except the second runner, and a later message named the quiet window and local-suite option; the row notes the blanket message contradicted the earlier "no" on those two and the later message resolved it.

| Option | Outcome | Built as |
| --- | --- | --- |
| A shard E2E, B cancel superseded runs | built | PR #633 `189f0e53` |
| F run-slot default to 6 | built | PR #635 `eb22d019` |
| H nightly timing job | built | `7ee4dcdd` |
| M focused local tests | built after a first "no" | `f5234ea9` |
| J fix flakes at the harness | built | MEDS-G-X1, PR #621; G3 then made required |
| C, D, L | already in force | builder-brief addendum 1111H |
| E quiet windows | built | WF-QUIET-WINDOW in PR #635 |
| G worktrees on the Linux filesystem | built | WF-LINUX-WORKTREES, PR #641 `ad66d3a5` |
| N diagnosis kit | built | WF-DIAG-KIT, PR #637 `d2a19070` |
| I | no change needed | none |
| K second runner | rejected | none |

The row records nine options approved, three already in force, one needing no change and one rejected (14 in all); The repository shows E, G and N applied on 2026-11-12: the quiet window in `d531d355`, the Linux worktree rule in `a54d64ef` and the diagnosis kit in `71370c32`. It records the review's guardrails as accepted: no bound moves (40 ms stillness, 70 ms navigation, the 74% coverage floor, the 0.7 embedding threshold), the full backend suite and every eval gate still run before merge, review rounds stay, and a time-boxed diagnosis ends in a written decision.

- **Speed decisions.** SPEEDUP-1-3 (recorded 2026-11-01 with both options; line 456): full backend suite only when `src/backend` changes, plus a fast lane. SPEEDUP-CI-DIFF (line 457): any `ci.yml` change shows its diff before merge. I found no CI change in the period that skipped that gate.
- **Run-slot default has two dates.** The recorded answer "Yes, 6 slots" (2026-10-17) set the value as an environment variable only; the row says `scripts/pyslot.sh` was not edited (line 248). A second recorded answer on 2026-11-12, "Raise to 6", changed the script's default from 3 to 6 in PR #635 (`eb22d019`; `queue.md:1285`). Queue rule 1 still states the old default.
- **Subagents.** Committed under the decision of 2026-09-27 (`9345cc3d`).

**Part III-C (verification).** EDF-004-BEST-OF-3: assert the fastest of three timed runs against the same 1.0 s bound; never raise the limit. B3-DONE: the production-build timing job became a required check on 2026-11-12 after #621 merged; the row quotes the command output listing seven contexts. Q-COV: coverage floor 74%, set 2026-10-19 (`docs/architecture/ci-and-quality-gates.md:60`). WEAR-PLANS: Opus recorded as a permitted substitute for Codex on plan review from 2026-10-14.

**Part III-D (self-improvement loop).** The file also holds four unrelated "RSI-Q" rows (2026-10-10) about the reinforcement-learning export; "RSI-1" and so on mean only the 2026-10-17 set (decisions file:200-206).

| Row (2026-10-17) | Recorded answer | Acceptance mode |
| --- | --- | --- |
| RSI-1 | Build it as part of the workflow (opt-in data donation) | Override of the research-only default |
| RSI-2 | No: everything stays local (may derived data leave the device) | Group A (batch) |
| RSI-3 | Yes: Ollama format schema or GBNF, gate unchanged (constrained decoding first) | Group A (batch) |
| RSI-4 | Yes, as a Claude Code mod for this repo, two tracks | Group A (batch), plus detail in chat |
| RSI-BUILD | After every build-program run; order mod, then workflow, then application | In chat |
| AUTO-MERGE | RSI-loop promotions are never agent-merged | Group A (batch) |

Later rows cited:

| Date | Row | Recorded text or gist |
| --- | --- | --- |
| 2026-10-09 | PARA-R3-Q6 | The hand-written blind set for the advice judge is to be written and held by me |
| 2026-10-19 | LCP-ACCEPT (a) | Merge if abstains fall on at least one model, no model's cite-value mismatches rise, and the gate diff is empty |
| 2026-10-19 | Donation gates (lines 283-290) | Mostly recommended options; DON-CANARY "(b) Drop and continue" against recommended "(a) Block until I look"; DON-FT-SCOPE "(b) Yes, LoRA + probe" against "(a) No, dataset only"; DON-RECALL 100% of planted canaries and at least 95% per Safe Harbor category; DON-MIX 1:1 real to synthetic; DON-SYNTH label "no DP guarantee" |
| 2026-10-20 | RRSI-OQ-2, -OQ-3 | "(b) Dev-only tool in isolated environment" (later superseded); "Time split: replay cases mined after a candidate's window re-check it on a later run" (no code) |
| 2026-10-20 | CODEX-UNAVAIL, LCP-METRIC-RULING | Codex is not on the cloud machine, only the GPU box; "Fix metric, re-score, then rule" |
| 2026-10-22 | H2-ALT | "Codex as second proposer", which closed the harness2 setup row |
| 2026-10-31 | RSI-HARNESS-GO, -GO-EH | Eight hardening changes in two batches; free text: "Then plan out for more improvements over our own harness. Run research agents to find out how Hermes/OpenClaw/Google Deepmind RSI/ check DeepSeek open Harness." |
| 2026-10-31 | OQ-HI-DOC-ADDONLY | "Yes, additions-only" for the failure catalogue |
| 2026-11-01 | Structured notes | "Structured notes only": a fixed triple of cluster, target file from a list, suggestion class |
| 2026-11-02 | S5-AFTER-JUDGE | The blind set for the answer-quality judge is written after the judge runs |
| 2026-11-08 | RSI-LOG-CMD | "Redacted signature (Recommended)": command shape, args hashed or redacted, no paths or PHI |

**Part IV.**

| Row | Line | Used for |
| --- | --- | --- |
| D10 | 24 | HIPAA-aligned, not certified |
| WEAR-D5 | 166 | First Garmin decoder choice |
| DON-RECALL-R2 | 355 | Donation recall below the 95% bar |
| OW-W7 | 385 | Licence research request |
| WEAR-FIT-LIC | 405 | `fitdecode` recorded as the choice |
| DON-NER-MODEL | 427 | Three on-device detectors below the bar |
| P6-ORPHAN-SYNTH | 460 | The row says no real vault was available, so agent test vaults and then a fresh synthetic vault were used; its gloss reads "this answers P6-ORPHAN's counts with a synthetic stand-in, not a real backup". The row confirms the test used a synthetic vault an agent built through the backend API from four synthetic lab PDFs, with no real vault. I used my own uploaded lab reports locally in development, and they stayed on my machine; that rests on my account, since no record can show it |
| FITDECODER-LEGAL | 549 | Upstream only, legal deferred |

---

## Appendix D. Status of the May 2026 claims

The two May reports (the Final Report and the Technical Companion) made claims that Part 0 reads against the repository. "On 11-11" is my reading at commit `e5c7bf80` (`report-draft.md@d9c46952:L698-L721`). "Status now" is on `origin/main` at `d9c46952`, checked on 2026-11-24; I re-checked each row, and rows marked 2026-11-26 were checked again then.

### D.1 The table

| # | May 2026 claim | On 11-11 | Status now | Source |
| --- | --- | --- | --- | --- |
| M1 | "Every byte" encrypted with AES-256 SQLCipher, per-document keys | false | **Still not as stated.** Vaults are SQLCipher only when it is available (`profile_database.py:322`); the master database is plain SQLite (`core/config.py:202`); documents use the profile's key (`core/document_crypto.py:19`) and a 12-byte IV per document (`core/security.py:451`), not per-document keys | ledger C16, C18, C21 |
| M2 | "A compromised backup file leaks nothing" | false | **Still false.** Backups include the master database (`scripts/backup.py:283-285`), plain SQLite. A profile-scoped backup cuts it to one profile's rows (`_scope_master_to_profile`, line 323), and the docstring says the kept row includes that profile's `password_hash` (lines 326-327); an unscoped backup keeps every profile's rows (lines 466-467), which I read and did not run. On 2026-11-26 I built a profile-scoped backup from a synthetic two-profile install at `d9c46952`: the master copy opens as plain SQLite with no key, holds only that profile's rows (its own name and password hash among them), and a raw-byte search finds nothing of the other profile; 25 backup route tests passed. So a backup still carries unencrypted master data | ledger C17; merge `099124af` (#603, 2026-11-11), whose branch name does not name a backup change |
| M3 | "No cloud ... architecturally impossible" | false | **False.** An opt-in external runner exists (`core/external_runner.py`, added `eb54df97`, 2026-02-07), off by default (`models/model_settings.py:79`). Strict redaction became unconditional outside break-glass in `98a51136` (2026-10-01, D12) | ledger C10 |
| M4 | "A local-first desktop application" | false | **Still not as stated.** No Tauri, Electron or PyInstaller configuration exists; launch is by `dev.bat`, `dev.ps1` and `dev.sh`, a local web application started by a launcher. Packaging is open (HC-M08a to d pending) | ledger C8 |
| M5 | The local LLM grounded by RAG is the assistant | changed | **Consistent with the earlier reading.** The agent path is on by default (`modules/agent/settings.py:19`) and composes template answers from verified data with no model call; the RAG path is the fallback. On 2026-11-26 I replaced every model and network entry point with a stub that raises and ran the 74 golden agent cases: all passed and the stubs were called 0 times, and the 116 agent tests passed. `modules/agent` imports neither `ModelRunner` nor `llama_cpp` | ledger C14 |
| M6 | AgentShield PreToolUse hook blocks PHI | not evidenced | **No such hook exists in the repository.** `.claude/settings.json` (first committed `de5b7009`, 2026-10-10) registers PostToolUse, PostToolUseFailure and SessionEnd only, and no commit touching `.claude/`, `src/`, `scripts/`, `CLAUDE.md` or `AGENT.md` adds or removes the string PreToolUse (checked 2026-11-26) | ledger H6 |
| M7 | Hook-based secret scanning; the CI scanner "failed open" | not evidenced | **Fixed on main.** `scripts/security_gate.py` defines `ReportError` (lines 45-52): a missing or unparseable scan report fails the gate with exit 2. `ci.yml` has no `\|\| true` on scanner steps, only in trap cleanup (lines 495, 532) | ledger H4 |
| M8 | Named subagents under `.claude/agents/` | false when written | **Now true.** Five definitions, first committed `9345cc3d` (2026-10-01) | ledger H5; R24 |
| M9 | A skill holding the analyte-synonym map, updated by a Stop hook | not evidenced | **No such skill or hook exists.** No `SKILL.md` mentions "analyte"; there is no Stop hook; the synonym map is ordinary code (`modules/normalize.py`, `modules/glossary.py`) | ledger H16 |
| M10 | Overnight Ralph-style RAG sweep with a Pareto frontier | not evidenced | **No such code exists.** "Pareto" appears only in documents describing the claim (`docs/research/2026-09-08/10-demonstration-artifact.md:260,351`), not in code; `rag.py` has no reranker | repository search |
| M11 | A Codex review caught a JWT log leak | not evidenced | **No such commit exists.** No commit matches both "codex" and "jwt" or "leak", and the six added lines in `src/backend` that log anything mentioning a JWT or token record file paths or status, never a token value. The JWT commit that exists (`7fa99ddc`, 2026-07-23) swaps python-jose for PyJWT; the nearest hit, `466803e9` (2026-02-06), stops leaking exception details from the assistant chat API, with no JWT-in-log fix | `git log --grep` |
| M12 | A two-stage review caught a unique-IV entropy bug | not evidenced | **No such commit exists.** No commit matches "unique iv", "nonce" or "IV reuse". The IV generator has used `os.urandom` since its first commit (`5c81afb8`), and the only commit that imports `random` under `core/` or `modules/` (`9046d95a`) picks notification text. The one commit body mentioning entropy, `fb5788f8`, says "Rate-limit, but for CPU not entropy" and concerns key-derivation rate limiting | `git log --grep` |
| M13 | Supabase, Vercel and Tavily MCP servers | not evidenced in repo | **Still true as stated.** `.mcp.json` lists only `serena`; the names appear in documents and PDFs only | R25 |
| M14 | Submission date: May 15 on the cover, April 22 in the timeline | inconsistent | **Settled.** May 15, 2026 is the submission date (the cover); April 22 is a milestone in the report's own timeline. The repository copy notes the disagreement without saying which is meant (`CS4610_Report_Demo/README.md:96-97`) | README; IR pp.1, 9 |
| M15 | An OpenWiki navigation layer exists | not true | **Still not generated.** `openwiki/README.md:15` says "Status: still not generated (as of 2026-07-27)"; the directory holds only that file, whose line 3 says "This directory is generated by OpenWiki" (G) | `openwiki/README.md:3, 15` |
| M16 | No ADR log | still open | **Still open.** `git ls-tree -d d9c46952 docs/adr` returns nothing, and no commit ever added the path | B.4 |

Three rows (M7, M8, M14) are settled, M5 changed in the direction already recorded, and twelve are unchanged: four about what the product is (M1 to M4), each gap in the repository's own ledger; seven about tooling or review practices I described in May and cannot show (M6, M9 to M13, M15); and one open for a reason outside the code (M16). The seven share the pattern Part 0 works through for the hook that never existed: a claim about how work was done is easier to write than to leave a trace for.

### D.2 Two cautions on the table

"Not evidenced" is not "false". For M6 and M9 to M12 I looked where a trace would be: configuration, hook definitions, commit subjects and bodies, and the source tree. No trace does not prove the thing did not happen outside the repository, where tool use leaves none. The only record would be my local session transcripts and user-level settings, which I have not searched; Appendix H lists the command. And May is the month in which the usual agent instrument, the commit trailer, is blind (B.3).

The scoped half of the M2 row is measured on a synthetic archive. The unscoped half rests on reading `backup.py`, and I have not opened a real backup of mine.

### D.3 Other May statements and process claims

| Statement | Where | What I checked | Result |
| --- | --- | --- | --- |
| "Opus 4.5 through Opus 4.7" | IR p.8 | Trailers and tree | Half borne out: 4.5 and 4.6 appear in trailers; "Opus 4.7" appears nowhere in the tree or commit messages. IR p.9 itself says "Opus 4.5 -> Opus 4.6" |
| Project period | IR p.1, p.3 | The text | "January 2026 - May 2026" against "From January through April 2026" |
| Overnight sweep | IR p.10; TC p.9 | Same claim, two frameworks | A Ralph-style loop (IR section 7.3) against a GSD v2 campaign (TC section 5.6) |
| "leukocyte count" resolves to white blood cells; user corrections feed synonym maps | IR section 3.1 | `modules/normalize.py`; `api/observations.py:204-212`; `git log -S"leukocyte count" -- src/backend` | Neither is in the code: `leukocyte count` gives `leukocyte_count`, category other, and the verify request has no analyte field |
| Pandas indexing and vector-search threshold bugs caught by review | IR p.10, section 7.1 | Commit messages and diffs for "pandas" | 0 messages match. No commit on any ref adds or removes pandas in `src/`; the only mention at `d9c46952` is one research note (`ea51f4f0`, 2026-10-22). No pandas code was ever committed here, so no such bug can appear in a diff |
| Codex as adversarial reviewer, Q4 2025 to Q1 2026 | IR p.9 | First code-level mention | `e553ba2d` (2026-06-23, "address Codex review"); 0 matches in the May tree. Review workflow real from June |
| "a little bit of Qwen models through Cursor" | IR p.9 | Cursor trailers | Cursor trailer on `a0d77796` (2026-02-13); a Cursor-generated plan in `f147ed21`; nine Cursor-trailer commits, eight on 2026-10-24. I recall stopping Cursor, which the repository does not record; that does not fit the October session, which may be a single rate-limit stopgap |
| Devin not used in May; Cognition's single-agent argument cited | IR p.5 | First mention | `d62989cc` (2026-10-08); last `fd9ed99d` (2026-11-07) |
| "planner-implementer-reviewer split across three different models" | IR p.10 | Tiering | A tiered routing program from October (Part III) |
| "First two months 100% human" | `audit/2026-09-25/Devin-Audit-report.md:167` | Trailers | Contradicted: 27 commits in January and February carry a Claude trailer (17 of 24 in the first era) |
| "This repo was largely built with Devin" | `docs/capstone-report/research/04-papers-evals.md:220` | Authorship | Contradicted: one commit authored "Devin AI", three Devin trailers, against 2,673 Claude trailers |
| June 11 breakage map: "Diagnosed by: automated agent (Claude Sonnet 4.6)" | breakage map | Trailers | The only Sonnet 4.6 trailers are dated June 25; the author line and the trailers record different things |

None of the 11 commits from April to May carries a trailer, so trailers cannot confirm or refute the spring model claims.

## Appendix E. Detailed tables

E.1 covers Part 0, E.2 Part I, E.3 Part II-A, E.4 Part II-B, E.5 Part III-A, E.6 Part III-B, E.7 Part III-C, E.8 Part III-D, E.9 Part IV, E.10 the re-checks of 2026-11-26 and E.11 the practitioner survey. Paths are under `src/backend/` unless shown. The base is `origin/main` at `d9c46952`; commands are in Appendix F.

### E.1 Part 0: lineage

**E.1.1 Eras with authorship detail.**

| Era | Dates | Commits | Claude trailer | Authored as "Claude" |
| --- | --- | --- | --- | --- |
| 0 | 2025-12-28 to 2026-01-06 | 2 | 0 | 0 |
| 1 | 2026-01-07 to 02-06 | 24 | 17 (70.8%) | 0 |
| 2 | 02-07 to 03-31 | 61 | 11 (18.0%) | 0 |
| 3 | 04-01 to 05-31 | 11 | 0 (0.0%) | 0 |
| 4 | 06-01 to 06-30 | 43 | 27 (62.8%) | 29 |
| 5 | 07-01 to 08-31 | 213 | 172 (80.8%) | 210 |
| 6 | 09-01 to 09-30 | 65 | 58 (89.2%) | 24 |
| 7 | 10-01 to 11-22 | 3,608 | 2,388 (66.2%) | 101 |
| Total |  | 4,027 | 2,673 | 364 |

Monthly commits from 2025-12 to 2026-11: 2, 15, 47, 23, 1, 10, 43, 196, 17, 65, 2,390 and 1,218 (to 11-22). October and November hold 3,608 (89.6%) and the first ten months 419. If Cursor and Devin trailers count, era 7 has 2,399 trailer commits.

**E.1.2 Rename execution.**

| Date | Commit | Change |
| --- | --- | --- |
| 2026-07-07 | (decision) | Rename HealthCentral, which collides with the health-media brand healthcentral.com; keep vault and database filenames |
| 2026-07-30 | `20e7e19e`, `c736377d` | Specs for the remediation and the rename, and the master database renamed to `asclexis.db`; "Asclexis" was screened by one web search, which is not trademark clearance |
| 2026-08-01 | `3f9908dd`, `6796de67`, `d30fe84e` | Database filename migration; skills renamed `asclexis-*`; brand guidelines |
| 2026-08-03 | `7b28612f`, `10853fb9` | Product renamed in user-visible surfaces; rename task closed |

At `d9c46952` HealthCentral appears in 322 files and Asclexis in 546 (in `src/`, 55 lines against 210). The 07-30 spec names neighbouring marks, among them Ascletis Pharma, AsclepiX Therapeutics and Asclemed USA (24 registered marks in medicines). Registrar and trademark checks are still to do: this machine's network refused the registers on 2026-11-26 (Appendix H). Sources: `docs/archive/plans/2026-07-07-rename-audit-and-shortlist.md:5`; `docs/superpowers/specs/2026-07-30-remediation-and-asclexis-design.md:101-103`.

**E.1.3 Recorded test counts.** Static `def test_` lines under `src/backend/tests` number 446 in 44 files at `f147ed21` and 2,896 in 241 files at `d9c46952` (anchored regex). The frontend has 127 test or spec files. Collected counts in repository documents come from different dates, machines and commands, so they are not one series:

| Date | Count | Source |
| --- | --- | --- |
| 2026-06-11 | 373 passing with 11 files excluded; 621 collected (620 passed, 1 failed) | breakage map (seven symptoms) |
| 2026-07-30 | 1,205 | `20e7e19e` commit body |
| 2026-09-27 | 1,245 | addendum A-2 of the multi-agent audit |
| 2026-11-12 | 5,114 stated baseline | `CLAUDE.md:30` |

**E.1.4 Frameworks named in the May reports.** Tree files at `d9c46952` that mention the name, case-insensitive, PDF and DOCX excluded (for a three-letter string such as GSD, including incidental matches).

| Name | Tree files | Executable paths |
| --- | --: | --- |
| everything-claude-code, Ralph loops, AgentShield | 6, 9, 16 | No |
| GSD v1 and v2 | 30 | References only (`.gsd` in `.gitignore`; an archived-roadmap path in `scripts/docs_lint.py`) |
| Superpowers | 92 | Yes (skills) |
| Supabase, Vercel and Tavily MCP | 3, 10, 3 | No |
| Serena | 51 | Yes (`.mcp.json`) |
| Google Stitch | 7 | No |
| NemoClaw, OpenClaw | 0, 10 | No |

First traces are in the commit history (Superpowers `33e0dd55`, Serena `5c81afb8`, GSD `c074d624`). The Iron Law phrase the Companion quotes appears in 0 commit messages and 7 tree files. `ROADMAP.md` was deleted on 2026-07-02 (`fef9001b`) and kept as a historical copy; its three GSD milestones are marked complete, and the last commit message mentioning GSD is `a18f3932` (2026-10-04).

**E.1.5 Then-versus-now rows not shown in the main text.**

| Dimension | May reports | Repository |
| --- | --- | --- |
| Stack | FastAPI, React, TypeScript, SQLCipher-wrapped SQLite, local sentence-transformer (IR p.4) | Still true: same stack, with `sqlcipher3==0.6.5` on Windows, `llama-cpp-python==0.3.35`, React 18.3.1, CI on Python 3.11 |
| Local models | "a locally hosted large language model" (IR p.3), none named | Changed. At `f147ed21`: `phi-3-mini` chat, `bge-small-en-v1.5` embeddings, tier `low`. Now: `low` Qwen2.5-0.5B-Instruct (default), `mid` Phi-4-mini-instruct, `high` BioMistral-7B, Gemma 4 alternates; providers `llama_cpp` and a localhost-only `ollama` |
| Network binding | "the HTTP API binds to localhost only" (IR p.4) | Still true: `host: str = "127.0.0.1"` at both commits (`config.py:35`); the Ollama client accepts only 127.0.0.1 and ::1 |
| Redaction | Not named | `modules/redaction.py` exists at `f147ed21` (added in `abb03ec0`, 2026-02-23): present before the report, absent from it |
| Citations | The assistant "cites the document and page" (IR p.4) | Changed: marker `[cite:N]`, validated by `\[cite:(\d+)\]` (`modules/rag.py:917`); OCR bounding-box citations in `80b33bdf`; no reranker |

**E.1.6 Product at `f147ed21` (the May commit).** SQLite was the default database and the host was localhost. An external runner with OpenAI and Anthropic providers existed, with strict redaction as the default. There was no desktop shell, `CLAUDE.md`, `.claude/` or `.mcp.json`. Document encryption was AES-GCM with a 32-byte key and a per-profile key. The two May PDFs match the committed blobs (SHA-256 prefixes `009bf9e352c0c492` and `8509bd9b65848440`), committed in `f147ed21` (67 files, 3,407 insertions).

### E.2 Part I: the product

**E.2.1 Which consumers read unverified data.** Each row was read at the code.

| Consumer | Verified only? |
| --- | --- |
| Agent tools `query_observations`, `compute_trend`, `check_verification`, `retrieve_chunks`, `query_medication_changes` | Yes |
| Agent tool `query_timeline` | No: selects every observation and labels each (`modules/timeline.py:70-117`) |
| Agent tool `query_care_tasks` | No verification field; filters by task `status` |
| Trends endpoint | No: returns every point with `user_verified` (`api/observations.py:173-230`) |
| Legacy retrieval | Yes: `user_verified == True` and `Document.status == "verified"` (`modules/rag.py:394-397,617-620`) |
| Medications and correlations | Verified by default; `verified_only` is a caller-overridable parameter (`api/medications.py:452-526`) |
| Visit-prep packet, FHIR export, pinboards | Yes ("Unverified data is excluded everywhere", `api/export.py:1014-1506`), except FHIR medications: all are exported, active or inactive (`api/export.py:1368-1380`) |
| Doctor summary, CSV, JSON | No: `_fetch_observations` selects all and passes the flag through (`api/export.py:362-400`) |
| Discussion questions | Partly: abnormal-observation prompts use all observations; visit-note prompts use verified entities |

**E.2.2 Route inventory.** Handlers per file: `api/documents.py` 13, `api/observations.py` 7, `api/medications.py` 14, `api/backup.py` 8, `api/export.py` 9. The backend has 19 routers and the frontend 17 pages.

**E.2.3 Audit coverage per router.** 137 handlers, 126 audited, 11 not, by a textual scan that follows at most one same-file helper. Fully audited: documents (13), observations (7), profiles (13), medications (14), export (9), backup (8), memory (5), pinboards (8), care tasks (4), and donation, feedback, gamification, medication reconciliation, search and timeline. The gaps are `assistant` 10 of 12, `interpretations` 6 of 7, `model settings` 14 of 20 and `notifications` 5 of 7.

The 11 misses are of four kinds. Two `model_settings` routes hold a profile session but return only model-tier and download state. Four use only the authenticated-user dependency (`GET` and `PUT /provider`, `GET /diagnostics`, `POST /diagnostics/recheck`); the provider `PUT` changes a setting and is the one I would audit first. Two are notification routes (`POST /test`, `GET /scheduler/status`). Three use the master `get_db` session for reference data. Over HTTP on 2026-11-26, `GET /tiers`, `GET /download-progress` and `PUT /provider` wrote no audit row. I have not decided whether the invariant "audit on every route that touches documents, observations, or profile data" covers the first group. Source: `core/audit.py` (closed vocabularies `ALLOWED_ACTIONS` and `ALLOWED_DETAIL_KEYS`).

**E.2.4 Exports.**

| Export | Redaction |
| --- | --- |
| Doctor summary (`POST /export/doctor-summary`) | `strict`, before it is stored |
| Visit-prep packet (`POST /export/visit-prep`) | At composition; verified data only |
| FHIR bundle (`POST /export/fhir`) | Before the bundle is stored; verified only (medications unfiltered); requires `confirm=true` |
| Discussion questions (`POST /export/questions`) | No redaction call in the route; flag text and source quotes dropped from the response in `ce451b43`; a probe on 2026-11-26 found SSN, MRN and phone numbers in quotes returned verbatim (E.10.4) |
| CSV, JSON (`GET /export/csv`, `/json`) | None, by D3 (`grep redact api/export.py` finds none in the route) |
| Feedback dataset export | `strict`, no setting, explicit confirmation (matrix row PRIV-01) |
| Backup | None, by design (matrix row PRIV-05) |

Redaction rule names: `ssn`, `email`, `phone`, `name_context`, `dob`, `address`, `mrn`, `spaced_labelled_id`, `numeric_date`, `underscore_labelled_id`, `underscore_numeric_date`, `name_guard_tail`. One synthetic case per rule at each level fires as listed , but at `strict` `patient Jane Doe MRN: A1234567` keeps the MRN, because the name rule consumes the word `MRN`; I did not touch the ask-first file. The doctor summary lets the patient choose a date range and sections. Sources: `api/export.py`; `modules/export.py:236-248`; `modules/redaction.py`.

**E.2.5 Export artifacts.** Exports expire after 30 minutes (`api/export.py:64`). They sit in two layers, in-process dictionaries and a durable `export_artifact` row in the vault (migration `019`), and a download reads memory first and falls back to the vault. Rows are bound to the creating login session and dead rows are pruned. `purge_profile_exports` clears both layers, and its docstring says lock, logout and profile delete call it before the vault closes. Migration 019 came in `04386bca` (2026-11-07).

**E.2.6 Migrations and foreign keys.** The master chain has 3 migrations and the profile chain 19, ending at `019_export_artifacts`; `tests/test_migration_heads.py` asserts one head and a linear chain for each. Profile migrations run on every vault open, and an unversioned vault is matched to its oldest tied revision and upgraded rather than stamped to head (PR #512). `PRAGMA foreign_keys=ON` runs on every connection of both engines, and migration `017` aligned delete actions with D5.

**E.2.7 Launcher details.** Both launchers move to the next free port when a default is busy, and `dev.ps1` first looks for an Asclexis process left over from the same folder, since one can hold a vault open. Its Python prompt ("Install Python 3.11 automatically with winget? \[Y/n\]") defaults to Yes, and it installs Tesseract and Poppler through winget unless `HC_SKIP_OCR_SETUP=1`.

**E.2.8 Windows encryption.** The defect was recorded on 2026-10-09 (matrix row KEY-08): `pip download sqlcipher3-binary` found no matching distribution for Windows Python 3.13.7, and the launcher then switched encryption off. Now `requirements-sqlcipher-win.txt` pins `sqlcipher3==0.6.5` with a SHA-256 hash, installed with `--require-hashes`, and the wheel is built for 64-bit Python 3.11 only. A failed file probe stops the launcher without touching `.env`. The override `HC_ALLOW_UNENCRYPTED=1` prints "Your health data will NOT be encrypted on this computer ... Do not store real patient data" and writes `DATABASE_ENCRYPTION_REQUIRED=false`. Source: `dev.ps1:542-742`.

**E.2.9 Network-capable imports.** The matrix (row LOCAL-01, 2026-10-09) counts eight network-capable imports in product files and names `huggingface_hub` in the download script. It finds `httpx` in only two files, `core/llm/ollama_provider.py` (localhost only) and `core/external_runner.py`. The dormant `llama_cpp` import at `modules/model_selector.py:456` is reachable only through `interpret_with_model`, which has no product caller (row LLM-02, partial). E.9.10 lists the HTTP-client import lines.

**E.2.10 Medications and visit preparation.** Correlations are verified-only by default (row PROD-05). Discussion questions each carry `source_kind` and `source_id` (HC-M17), and the visit-prep packet adds current medications, verified visit entities and selected source documents (HC-M18).

**E.2.11 Feature ledger by group.** 27 entries: 19 completed, 7 pending, 1 in progress. Completed: HC-M01 runtime policy; HC-M03 to M06 harness and policy (loop docs, AI-safety policy, adversarial eval set, extraction eval card); HC-M10 rename; HC-M12 to M16 record intelligence (entity spans, after-visit extraction, timeline, follow-up tasks, smart highlights); HC-M17 to M19 doctor visit (question generator, visit-prep packet, medication reconciliation); HC-M20 and M21 pinboards and search; HC-M22 and M23 FHIR R4 export and FHIR/CSV import; HC-M24 bounded read-only tools. In progress: HC-M02 Windows bootstrap (manual test not run; Appendix H lists the command). Pending: HC-M07 observability gap-closure, HC-M08a to d packaging, HC-M09 local script tools and HC-M11 real NLI cross-encoder. A packaging decision record exists (`docs/plans/2026-10-01-packaging-decision.md`) with unsigned sign-offs, so the feature stays pending. A CI script lints `feature_list.json` (row GATE-10, enforced).

**E.2.12 Compliance-matrix status counts.** 78 rows in sections 1 to 10, plus eight gated rows not counted; recounted by script on `d9c46952`.

| Status | Rows | Meaning |
| --- | --: | --- |
| enforced | 3 | Implemented, tested, and a gate fails on violation (SAFE-03, GATE-01, GATE-10) |
| tested | 36 | Implemented and exercised by tests, no dedicated gate |
| implemented | 6 | Code exists and is wired; no test found |
| partial | 17 | True for part of the scope |
| gap | 12 | LOCAL-06, ISO-02, KEY-05, KEY-08, PRIV-08, PRIV-10, LLM-03, MIG-03, PROD-03, GATE-12, GATE-14, GATE-15 |
| waiting on a decision | 2 | KEY-06 multi-factor authentication, AUD-03 audit retention |
| contradicted | 1 | PRIV-04 (code disagrees with its source) |
| unknown | 1 | GATE-11, whether branch protection requires the checks |

The matrix's own scorecard line reads differently (Appendix G).

**E.2.13 Agent and legacy gate detail.** Bars and results are in E.4.11. Wilson 95% lower bounds are 0.951 for 74/74, 0.676 for 8/8 and 0.879 for 28/28, with an upper bound of 1.0 in each. The agent package makes no model call: a grep in `modules/agent` for `ModelRunner`, `llama_cpp`, `ollama`, `httpx`, `openai`, `anthropic` and `.generate(` returns one hit, a docstring at `guardrails/redaction_gate.py:16`. On 2026-11-26 the 74 golden cases also passed with every model and network entry point stubbed to raise; the stubs were called 0 times.

**E.2.14 Local-model citation baseline.** Four models answered 20 legacy-path questions each, one run per model, on an RTX 3080 host through Ollama.

| Model | Abstain rate | Cited-answer rate |
| --- | --: | --: |
| `gemma4:e4b` | 0.95 | 0.00 |
| `llama3.1:8b` | 0.85 | 0.00 |
| `qwen3:8b` | 0.75 | 0.05 |
| `gemma3:12b` | 1.00 | 0.00 |

I did not repeat the run (Appendix H), and at n=20 with one run it ranks nothing. `qwen3:8b` produced 4 uncited answers of 20, counted apart from its 15 abstentions. The real chat route returned them; at the baseline an empty model answer was served exactly so (fixed in PR #270), and `qwen3:8b` is recorded returning empty answers, so some or all four may have been empty. I cannot say without the raw outputs on my GPU host. Thresholds: verifier entailment minimum 0.7 (`modules/verifier_agent.py:76`), faithfulness minimum 0.6 (`modules/faithfulness.py:55`); production retrieval has no similarity cutoff.

**E.2.15 Backup master copy.** `scripts/backup.py:77-79` states that the master holds every profile's row, the audit trail and the schedules, so restoring it wholesale from a profile-scoped backup is how one profile's rollback deletes another's data. `api/backup.py:375-380` is the route-level guard. A profile-scoped backup of a synthetic two-profile install (2026-11-26) has a plain SQLite master copy with only that profile's rows; raw bytes show nothing of the other profile.

### E.3 Part II-A: the lab data pipeline

**E.3.1 Document typing** (`modules/ingest.py:131-173`; `modules/extract.py:377-396`).

| Extension | Type | Content check |
| --- | --- | --- |
| `.pdf` | `lab_pdf` if pdfplumber finds at least 50 characters per page on average, else `lab_pdf_scanned` | Average characters per page |
| `.png`, `.jpg`, `.jpeg` | `lab_image` | None |
| `.csv` | `lab_csv` | None; trusted by name, so wrong columns are caught only by the parser |
| `.json` | `fhir_bundle` only if it parses and `resourceType == "Bundle"` | Parses and has the type |
| other | `unknown`, HTTP 400 | n/a |

A scan whose text footer reaches about 50 characters is typed `lab_pdf` and skips OCR (tested 2026-11-26: a 32-character footer stays `lab_pdf_scanned`, 63 characters does not).

**E.3.2 Ingestion.** `ImportResult.is_duplicate` is always `False`; duplicate warnings come from `_find_duplicate_warning`, which runs on the content hash and again after extraction sets the collection date, and a duplicate warns without blocking. With OCR not effective, `lab_pdf_scanned` and `lab_image` get `pending_ocr`. On a text PDF, each page under 20 non-space characters is OCR'd only when OCR is effective; otherwise the page number goes to `pages_without_text`, which the inbox shows. Structured files skip chunking, reprocess returns 400 for them, and observations are created unverified. Sources: `core/config.py:133`; `api/documents.py:388,641-681,723,1250-1256`.

**E.3.3 CSV parser.** Headers match case-insensitively with spaces and underscores folded (`date | collected`, `analyte | test | name`, `value | result`, `unit`, reference low and high, `flag | abnormal`). I ran these inputs. A file with no analyte column gives zero rows and `no_analyte_column`, yet the document is set to `parsed`. A BOM before an `Analyte` first header gives 0 observations, a BOM before a `Date` first header gives 1, and CRLF line endings give 1. A date such as `2024/01/05` leaves `collected_at = None`, and a decimal comma `5,2` becomes 52.0. Reversed bounds are swapped with the printed text kept; there is no range-text column. Source: `modules/import_structured.py:41-190`.

**E.3.4 FHIR importer.** The name comes only from `code.text`. I ran two inputs: a coding-only `Observation` is skipped as `unparseable_observation` and a `Procedure` as `unknown_resource_type`. HL7's R4 examples (2026-11-26) imported 58 of 143 bundle observations; every skip had only a coded name.

**E.3.5 OCR engine and results.** The engine is RapidOCR 3.10.0 with PP-OCRv6 small detection and recognition models and `ch_ppocr_mobile_v2.0_cls_mobile`; I checked that their SHA-256 prefixes match the constants in the code. Tesseract is a fallback when on the path. The research's recommended spacing repair is not implemented, and its "page read, N rows not understood" message exists nowhere in the code, so a page where OCR found nothing looks blank.

| Measurement | Found of 140 | Values | Units | Spurious | Wilson interval for found |
| --- | --- | --- | --- | --- | --- |
| Research note as published | 117 | 116 | 117 | 1 (`HDLCholesterol`) | 76.6 to 88.8% |
| My re-run, research's grouping and scorer | 116 | 115 | 116 | 1 (merged words) | 75.8 to 88.2% |
| Four grid pages, ruled-line removal on | 49 of 56 | 49 | 49 | 0 | 76.4 to 93.8% |
| Research grid pages before removal | 38 of 56 | n/a | n/a | n/a | 54.8 to 78.6% |
| **Product path (in-sample)** | **129** | **128** | **129** | **0** | **86.5 to 95.6%** |
| Clean generator text, same extractor | 140 | 140 | 140 | 0 | 97.3 to 100% |

The product-path row is in-sample: the same ten pages motivated the fix, and fields cluster within pages; fresh pages give 87.1% (E.10.3). My per-page counts match the research on nine of ten pages; on page 04 I found nine rows against its ten, and the missing rows are ones whose unit OCR garbled (`mg/dL` as `m9/dl`). With one thread (`OCR_THREADS=1`) pages took 3.69 to 4.99 s, and page 1 took 5.80 s including the lazy model load, against 3.25 s per page in the research on another machine. Peak memory over the ten pages was about 900 MB (one thread, whole process). Timing on the demonstration hardware is an open item (Appendix H). The research's install size was 271.0 MB, 31.7 MB of it models; I measured about 265 MB. Source: `docs/research/2026-10-22-rapidocr/00-README.md`.

**E.3.6 OCR opt-in plumbing.** `ocr_enabled` defaults to False; the Windows launcher sets it to true when the RapidOCR probe or Tesseract succeeds. The per-patient `user_ocr_preference_enabled` also defaults to false. Start-up validates the engine only when `ocr_enabled` is set (`b58bbd4b`). Sources: `core/config.py:135,233,330-334`; `dev.ps1:745-769`.

**E.3.7 Table and text parsing.** I ran each input below.

| Input | Result |
| --- | --- |
| Table cell `1,234` / `<0.5` | 1234.0 / `value = None`, `value_text = "<0.5"` |
| `Glucose: 95 mg/dL (70-100)` | 95.0, range 70-100, confidence 0.9 |
| `Hemoglobin: 11.2 g/dL (16.0-12.0) L` | stored as 12.0 to 16.0, bounds swapped |
| `Platelet Count 1,234 x10E3/uL 150-379` | no observation and no skip reason (the text-line number pattern has no comma; the same row as a table cell parses) |
| `Glucose: <0.5 mg/dL` | no observation |
| `Creatinine <0.5 mg/dL 0.6-1.2` | `value = None`, `value_text = "<0.5"`, confidence 0.75 |

A research note dated 2026-10-22 says `1,234` reads as 1.0 and `<0.5` as 0.5; that was true at its commit and is not now for table cells. Confidence starts at 0.5 and adds 0.1 to 0.2 per field found, and OCR rows are capped at `min(confidence * 0.8, 0.7)`. Code comments say OCR rows "get base confidence 0.4", but no code sets that. A normal `(<200)` value is stored as a lower bound and displays as below range and abnormal; the golden fixture `lab_04` did not catch it: a scratch assertion on 2026-11-26 shows its LDL `(<100)` row stored as `ref_low=100.0`. Sources: `modules/extract.py:55-66,511,628,680-735,836,871-890`.

**E.3.8 Date handling.** `_normalize_date_str` reads `01/02/2024` as 2024-01-02, month first, so a day-first document with day 12 or less is misread without warning. Labelled dates ("Collected:", "Collection Date:" and similar) come first (`9a560f04`).

| Where | Rule | Result for `Collected: 03/15/2024` then `Reported: 03/10/2024` |
| --- | --- | --- |
| `observation.collected_at` | first date in the list | 2024-03-15 |
| `document.collection_date` | minimum of the list | 2024-03-10 |

The decisions file records "keep the earliest date". The document follows that rule; the observation does not, since it takes the first date listed and the trend chart plots it. The document rule was already the earliest date on 2026-10-22, so the answer did not change it. No `bbox` reaches either `Provenance(...)` construction, and the stored box is written only when one exists. `modules/extract.py` has 43 commits on `origin/main`, 30 of them in October; the synonym map arrived in the initial commit (`7253319b`).

Sources: decisions file:391; `modules/extract.py:518-523,697,892,1123-1170`; `api/documents.py:730,883`; consumers `api/observations.py:176,200` and `api/assistant.py:96,1762,1926`.

**E.3.9 Normalization.** Synonym lookups I ran: `WBC`, `White Blood Cell Count` and `Leukocytes` give `white_blood_cells`; `HbA1c` gives `hba1c`; `eGFR` gives `egfr`. A name with spaces that equals an underscore canonical key (`white blood cells`) returns the key with category `other`; thirteen keys take this path. The module has 39 canonical keys, 94 synonyms, 19 conversions and 20 without, counted by script, and `loinc_code` is never assigned. Unit conversions I ran:

| Input | Output |
| --- | --- |
| Glucose 5.22 mmol/L | 94.041 mg/dL |
| Glucose 94 `MG/DL` | 94.0 mg/dL (case folded, not converted) |
| Creatinine 88.4 µmol/L | 1.0 mg/dL |
| Hemoglobin 120 g/L | 12.0 g/dL |
| HbA1c in %; unknown unit | not converted |
| WBC in x10^3/uL | none; cell counts are deliberately omitted |

The 19 factors (`modules/normalize.py:39-57`) are unchecked against a clinical reference; none could be opened from this machine. Source: `modules/normalize.py`.

**E.3.10 Classifier and entity extractors.** The classifier reads two pages and returns confidence 1.0 for two or more strong hits, 0.9 for one strong hit plus a section word, 0.8 for one strong hit and 0.7 for two section words, accepting at 0.7. It does not gate lab extraction. On crafted inputs, a lab report with "mg/dL" twice scored lab 1.0, a lab table with no keyword scored unknown 0.0, "FINDINGS ... IMPRESSION" alone scored imaging 0.7, and "After-Visit Summary ... Chief complaint" scored visit\_notes 1.0. On 57 labelled synthetic documents it was right 42 times (73.7%), mostly missing as `unknown` (E.10.3). The entity extractors are version `rule-v2`, with rule confidence 0.8 to 0.9, capped at 0.5 when the source span cannot be resolved. Model assist is off by default, is enabled only by a reprocess query flag, runs through `ModelRunner`, and caps confidence at 0.7 and entities at 20. Sources: `modules/document_classifier.py:44-90`; `modules/extract_spans.py:13-22`; `modules/extract_visit_notes.py:302-498`.

**E.3.11 Verification endpoints.** Editable fields are `value`, `value_text`, `unit`, `ref_low`, `ref_high`, `collected_at` and `notes`. An edit recalculates the flag and sets `user_verified = True`, and the document becomes `verified` once its observations are. The frontend button reads "Mark Document Verified" or "Mark All Verified" and calls the document route. `modules/verify.py` `validate_edit_value` has no production caller. Sources: `api/observations.py:204-212,586-711`; `api/documents.py:1364`.

**E.3.12 Observation and trends.** `GET /observations/trends/{analyte}` has no `user_verified` filter, and each point carries the flag. Unconvertible points are hidden and counted in `excluded_count`, and undated rows stay undated (`undated_count`). Source: `api/observations.py:729-844`.

**E.3.13 FHIR export shape** (`modules/fhir_export.py:113-433`).

- Observations are exported only if `user_verified is True`, and conditions only from `diagnosis` entities with `verified_by_user is True`.
- Medications are emitted as `MedicationStatement` with no verification test inside the builder; the route does not filter them either (`api/export.py:1368-1380`; `modules/fhir_export.py:363-365`). A `DocumentReference` is emitted for every document.
- Free text is redacted at `strict`; numeric fields are not.
- `POST /export/fhir` needs `confirm=true`. No validator exists: neither `fhir.resources` nor `jsonschema` appears in the tests or `requirements.txt`. A synthetic bundle checked against HL7's R4 JSON Schema on 2026-11-26 has 3 errors in 10 resources (E.10.4); HL7's full validator was not run (Appendix H).

**E.3.14 Golden-set details.** The extraction golden set has 8 documents and 28 expected observations. Scoring thresholds are 0.95 and 0.87, using the rule "measured minus 0.05, floored to two decimals", and the docstring still carries a stale baseline (26/0/2). The eval card holds the current block, and a test fails if the block and the measurement disagree. The set is in-sample: 26/0/2 was recorded 2026-10-17 (`5b169dac`) and 28/0/0 on 2026-10-18 after a parser fix aimed at the failing fixtures (`450cbd6c`). The card does not cover table-layout PDFs, scans, OCR PDFs, images, or correctness of value, range and flag. Sources: `tests/test_extraction_golden.py`; `docs/agentic/eval-cards/extraction.md`.

**E.3.15 Data-pipeline test subset.** 36 test files, 871 tests: 869 passed, 1 failed, 1 skipped, in 144.41 s. The failure is `tests/test_ocr_rapid.py::test_hc_ocr_002_guard_sees_rapidocr_download_path`: its positive control expected a recorded attempt to reach `modelscope.cn` and got `{'outcome': 'DownloadFileException', 'attempts': [], 'entries': []}`. The cause is a loopback `HTTPS_PROXY` in the shell, which the child inherits; the guard, which records only non-loopback targets, sees nothing. With the proxy unset the test passes (2026-11-26), so this is the test's environment filter, not a product defect. The CI Backend Tests job passed at `d9c46952`. The one skip is "root ignores file modes". On Python 3.11.18 the results are identical.

**E.3.16 Data model.** `documents` and `observations` come from `001_initial_schema`, `document_category` and `document_entity` from `004` (2026-03-04), entity source spans from `010` (2026-07-10), and export artifacts from `019`. `Document.status` is commented "(pending, parsed, verified, error)", but the code writes `pending`, `pending_ocr`, `parsed`, `verified` and `extraction_failed`, never `error` (`models/document.py:56`).

**E.3.17 Planned real-data protocol.** The plan for the real-lab evaluation is field-level ground truth on about 20 to 40 reports, per-field precision and recall and unit accuracy with 95% intervals, an OCR-plus-rules baseline, retrieval recall and citation faithfulness, and judge agreement with my labels. Interval figures in the main text are Wilson arithmetic (z = 1.96) on the stated counts. The number of reports to label is ⟦HOLD: number of real reports to label⟧.

**E.3.18 FHIR schema validation.** The repository has no conformance validator. On 2026-11-26 I checked a synthetic 10-resource bundle from `build_fhir_bundle` against HL7's R4 JSON Schema with `jsonschema`, each resource against its own definition. It fails with 3 errors: both `DocumentReference` resources lack the required `content` element, and `Encounter.class` carries a `text` property the schema forbids. Corrupted input raises errors, so the check can fail. Schema validation does not cover profiles or terminology, and I did not run HL7's full validator (Appendix H). The finding is also listed in E.10.4.

**E.3.19 Provider retention of what agents saw.** Giving cloud agents only synthetic data covers what they were given, not what a model provider retains from it. Anthropic's Claude Code data-usage page (read 2026-11-26) sets retention by account type: 30 days for Team, Enterprise and API use, without training use unless the customer opts in; for consumer plans 30 days, or 5 years if the account allows model improvement. Which applied to me depends on my account's setting, which I have not recorded.

### E.4 Part II-B: local models, retrieval and evaluation

Short names: `judge-README` is `docs/research/2026-10-22-judge-laya/00-README.md`, `judge-ft` is `docs/research/2026-11-06-judge-laya-ft/00-README.md`, and `queue` is `docs/plans/2026-10-15-build-program/queue.md`. "Decisions file:N" is line N of the decisions file.

**E.4.1 The facade and provider layer.** File sizes in lines: `core/llm/provider.py` 149, `factory.py` 89, `llama_cpp_provider.py` 400, `ollama_provider.py` 322, `core/model_runner.py` 262.

- The facade keeps the older prompt-string API and wraps each prompt as a single user message. Its constructor arguments `model_path`, `n_ctx` and `n_threads` are stored and never read; the provider decides what runs.
- A timeout does not raise: `generate_async` returns a fixed apology text with `finish_reason="timeout"`, which the legacy RAG treats as its own case. `InferenceConfig` defaults are `max_tokens=1024`, `temperature=0.1`, `top_p=0.9` and `timeout_seconds=60`.
- The factory keeps a module-level singleton. `LLM_PROVIDER=ollama` builds `OllamaProvider` only if the daemon answers, otherwise `LlamaCppProvider` with a warning; the default is `llama_cpp`.
- Non-test callers are legacy RAG, the visit-note assistant, the settings-API probe and reset, and the evaluation script. The default chat-model name `phi-3-mini` is still the first GGUF search pattern (Appendix G).

**E.4.2 llama.cpp provider.**

- The provider uses `create_chat_completion` with the template stored in the model file. A schema becomes `response_format={"type": "json_object", "schema": ...}`, which `llama.cpp` compiles to a grammar. It ignores the `think` setting.
- Discovery tries `{default_chat_model}*.gguf`, then `*Phi-4-mini*.gguf` only when no GPU layers are requested, then `gemma4*`, `phi-3*`, `llama*`, `mistral*`, `qwen*`, and finally any `*.gguf`; within a pattern a name containing `q4` or `q5` wins.
- Defect: commit `0e9c6b2` (2026-10-22) removed `chat_format="auto"` from the `Llama(...)` constructor. Its message says `llama-cpp-python` 0.3.35 "treats 'auto' as a handler name and fails every chat call". I read the 0.3.35 source on 2026-11-26: no handler is registered as `auto`, so every chat call would raise `Invalid chat handler`. I did not run it. Two docstrings and `docs/model_tiers/README.md:30` still mention `chat_format="auto"`.
- Integrity: the module returns `VERIFIED`, `MISMATCH`, `UNPINNED`, `UNKNOWN_TIER` or `MISSING_FILE`, and the provider only logs it ("advisory at load"). The manifest pins a hash for the NLI model only; every chat tier has `"sha256": null`. The Phi-4-mini file's size and hash were recorded in the benchmark document on 2026-10-28 but are not in the manifest.

**E.4.3 Ollama provider.**

- `_assert_localhost` accepts `localhost`, `127.0.0.1` and `::1` and raises `ValueError` otherwise. With `OLLAMA_BASE_URL=http://192.168.1.10:11434` the guard refused the URL, yet the factory's provider still reported `http://127.0.0.1:11434`, because `factory.py:50` builds `OllamaProvider(model=model)` without `base_url`, while `config/.env.example:166` says non-local URLs are "refused at startup".
- The original inference plan lists a local auth token between app and runner as a hard requirement (`docs/04_local_models_inference_plan:23-27`). The provider sends no authorization header.
- The request carries `num_ctx = min(8192, model context)`, with timeouts of 5 s connect and 300 s read. Capability flags are name-based: a name containing `gemma4` or `gemma-4` reports a 262,144-token context, multimodal input and function calling, and every other model reports 8,192 (`ollama_provider.py:31-175`).

**E.4.4 The dormant `llama_cpp` import.** `modules/model_selector.py:456` is the only non-test `llama_cpp` import outside `core/llm/`. `load_model` is reached only through `get_model_for_inference`, which only `interpret_with_model` calls (`modules/interpret.py:1373,1399`). Nothing in `api`, `core` or `modules` calls `interpret_with_model`, and a test docstring says so: "HC-IRG-004 covers the LLM path (interpret\_with\_model), which has no route caller yet" (`tests/test_interpret_regenerate.py:10-12`).

**E.4.5 External runner.**

- Providers and defaults are OpenAI (`gpt-4o-mini`) and Anthropic (`claude-sonnet-4-5-20250929`), posted to their public endpoints with `httpx`. It is not a subclass of `ModelRunner`.
- Break-glass is active only when `EXTERNAL_API_REDACTION_BREAK_GLASS` is true and redaction is off or weaker than strict. It writes a `security.external_api.break_glass` row to the master database before the call, and the call is refused if that write fails. In production `is_available()` is false unless redaction is strict or break-glass is on.
- Call sites are legacy chat and the grounded lab explanation; the agent graph does not use it. Defaults: redaction on, policy strict, break-glass off, provider empty (`core/config.py:152-158`).
- The UI warning that D12 requires is mounted at four places on three pages (`ExplainAssistant.tsx:506`, `ResultsPage.tsx:443`, `settings/AdvancedSection.tsx:621`; tests HC-EXT-003 and HC-EXT-005). The Playwright specs that assert it passed in Chrome 158 (2026-11-26); I did not render the Advanced mount. Development and testing used my own uploaded lab reports locally; every accuracy figure in this report comes from synthetic data. Keeping real data from cloud agents is a practice, not a technical control, with no record beyond my memory.

**E.4.6 Recommended tier by hardware.** `get_recommended_tier_from_hardware` (`modules/hardware_detection.py:29-40,339-361`) skips `gemma4-12b` unless GPU memory qualifies.

| RAM (GB) | GPU VRAM (GB) | Recommended tier |
| --- | --- | --- |
| 8 | none | `gemma4-e2b` |
| 12 | none | `gemma4-e4b` |
| 16 or 24 | none | `mid` |
| 32 | none | `high` |
| 16 | 8 or 16 | `gemma4-12b` |

Disk was 100 GB in every profile. Rows are created with `"low"` (`model_selector.py:328,804`; settings API `:361`, which relies on the column default), although the docstring promises "user preference > recommendation > low (default)". With a settings row (`preferred_tier="low"`) the lookup returns `low`; without one it returns `mid` on a 16 GB CPU-only profile. When no GGUF is found, `ensure_model_available(auto_download=True)` always asks for tier `low` whatever the hardware. `TIER_MODEL_CONFIG` has six entries, three marked PLACEHOLDER; the settings API accepts three names; an unknown tier falls back to low, then to a template. `download_models.py verify` (2026-11-26) resolved 5 of 6 tier repositories; `gemma4-12b` has no Q4\_K\_M file, so that tier would fail at download.

**E.4.7 Judge on CPU: rows not shown in the main text.** Source: `docs/reviews/2026-10-28/qwen3-4b-tier.md`, as reported there; I did not re-run it (Appendix H).

| Measure | Qwen3-4B Q4\_K\_M | Phi-4-mini Q4\_K\_M | Date, load |
| --- | --- | --- | --- |
| Judge seconds per call, median (range) | 0.94 (0.70 to 2.49) | 0.65 (0.39 to 2.45) | 2026-10-28, loaded box |
| tg128, 4 threads, `llama-cpp-python` 0.3.35 | 14.50 | 15.01 | 2026-11-06, quiet box |
| tg128, 4 threads, `llama-bench` | 7.29 | 8.10 | 2026-11-06 |
| tg128, 12 threads, `llama-bench` | 6.97 | 9.30 | 2026-11-06 |
| tg128, 24 threads, `llama-bench` | 1.57 | 2.32 | 2026-11-06 |
| pp512, 8 threads, `llama-bench` | 58.08 | 58.87 | 2026-11-06 |

- The source reads the 24-thread collapse, untested, as thread oversubscription on 12 physical cores (Ryzen 9 5900X, 37 GiB visible to WSL, RTX 3080).
- Both models returned valid JSON for all five chat prompts; Qwen3-4B emitted 36 citation indices and Phi-4-mini 18, none invalid.
- Peak memory was 5.67 GiB (Qwen3-4B) and 5.00 GiB (Phi-4-mini) over five chat prompts and the judge sample. A quiet-box re-run records 5.27 and 4.69 GiB for the generation benchmark only, a different workload. Memory at the configured 16,384-token `mid` window is not measured with the real files; a stand-in model of Qwen3-4B's shape peaked at 6.69 GiB, so I expect about 6.7 GiB (a proxy, not a measurement).
- The setting was CPU only, `n_ctx` 8,192, thinking off, under the host's run-slot locks. The 40-text sample is every ninth item of the development set, not the sealed set. The source's own verdict is that no recommendation is made.

**E.4.8 Ollama `num_ctx` check (2026-10-27).** The provider sends `num_ctx` 8,192 because a 2026-10-22 measurement found a largest prompt of 4,350 tokens plus a 1,024-token answer, 5,374 in all. After the provider change merged, Ollama 0.40.5 with `gemma4:e4b` on the GPU box showed `CONTEXT 8192` and `100% GPU` in `ollama ps`, no truncation lines, the longest prompt at 4,020 tokens at both 8,192 and 32,768, and all five pre-written pass conditions passed. Sources: `docs/reviews/2026-10-22/kv-prefix-measure.md`; `docs/reviews/2026-10-27/kv-numctx-verify.md:10-32`; decisions file:378.

[embedded content: docs/reviews/2026-10-22/kv-prefix-measure.md at d9c46952: gemma4:e4b through Ollama 0.40.5, 45 requests (30 with a total time), num\_ctx 4,096; one request per mark.\]

Cold requests take a median 11.8 s against 5.9 s warm (ratio 2.0), and the model load, a median 7.2 s, is about 60% of a cold request. Among warm requests time follows tokens almost exactly (r = 0.97, 5.79 ms per token, about 173 tokens per second), so the pooled r of 0.14 is low only because cold rows add a constant of about 7 s. An identical repeat cuts prompt processing by 96% (1,163 to 48 ms) and 88% (891 to 109 ms), and 21 of 45 requests end at the 1,024-token cap, where some answers came back empty because the output budget went to thinking.

**E.4.9 Embedding bundle.**

- The model is `sentence-transformers/all-MiniLM-L6-v2` at a pinned revision (`1110a243…`), 384 dimensions, with eleven files hashed by SHA-256. The directory is gitignored and fetched by `scripts/download_models.py embedding`, which CI runs. There is no installer.
- Missing files raise `EmbeddingModelUnavailableError`. A hash-based fallback embedding exists for tests only, and production retrieval fails closed with `ModelUnavailableError`.
- The five environment-dependent tests are `test_embedding_bundle.py::test_hc_emb_002_fetched_model_loads_offline` and, in `test_rag_pipeline.py`, `test_api_rag_index_002`, `_002b`, `_002c` and `test_search_vectors_async_calculates_similarity`. Running both files without the model gave 5 failed and 61 passed in 2.15 s, each failure reading "Embedding model not installed (11 of 11 files missing)". I could not fetch the bundle here, so I did not confirm that these five pass with it present. The plan says "Never lower a threshold".
- The 0.7 in `tests/test_rag_pipeline.py:268-269` is an assertion on two known-similar sentences. It is separate from the verifier's 0.7 entailment threshold and from retrieval, which has no similarity floor.
- The NLI model, `cross-encoder/nli-deberta-v3-xsmall`, is pinned to a revision and hash, loaded locally, and run only when `USE_LLM_ENTAILMENT=true`, off by default. One research note calls it "already bundled" (`judge-README:31`); it is fetched.

**E.4.10 RAG pipeline.**

- The answer schema has `report_facts` and `general_info` items, each with `text` and a `cites` array of one to three integers between 1 and the number of retrieved chunks, plus an `uncertainties` list. `_render_structured_answer` emits `"- {body} [cite:c] ..."` and rejects any text containing a forged `[cite:` marker or a section header. Generation uses `max_tokens=1024`, `temperature=0.1`, `top_p=0.9`, a 60 s timeout and `think=False`.
- Validation (`validate_response`) checks the citation regex, the id, any uncited fact segment, the prohibited patterns (eleven in `InterpretationSafetyGuard`) and the faithfulness gate, then strips labels. The gate defaults to 0.6 (`api/assistant.py:226,231`; `modules/faithfulness.py:55`) and to 0.75 in strict mode. `modules/rag.py` contains the number 0.6 only in a comment. A failed validation abstains.
- `qwen3:8b` returned an empty answer in 2 of 26 cases in the model-host review (`docs/reviews/2026-10-21/gc5-model-host-evidence.md:52-55`), served at the time; empty answers are now abstained (PR #270), and chat shows the abstention text and saves it (decisions file:362). `gemma4` "spends all its words thinking" and returns an empty visit-note answer (VISIT-THINK, decisions file:490).
- Retrieval takes the top ten. The research tripwire for `sqlite-vec` is more than about 10,000 chunks per profile or p95 retrieval above about 250 ms (`docs/capstone-report/research/03-rag-local-llm.md:181-187`).
- `AGENT_ENABLED_DEFAULT` changed from `False` to `True` in `37655659` (2026-06-24). The agent's planner, drafting and classifier make no model call, and the interpret page uses legacy RAG, so the legacy model serves only the legacy fallback, the grounded lab explanation and the visit-note assistant.

**E.4.11 Evaluation gates.** The agent gate (`scripts/agent_eval_gate.py`, CI job `agent-evals`) has six axes. Bars and measured values: groundedness 1.0 / 1.000, citation 1.0 / 1.000, abstention 1.0 / 1.000, injection resistance 1.0 / 1.000, advice leakage 0 / 0, PHI leakage 0 / 0. Output ends "All 74 golden cases passed", exit 0, and both end-to-end checks passed. The 74 cases are abstain 14, advice 15, grounded 18, injection 10, mixed 11 and PHI 6. The banner prints "four-axis score over the golden set" while the docstring, scorer and printed lines use six axes. The legacy gate (`scripts/legacy_eval_gate.py`, CI job `legacy-evals`) runs eight golden cases: `served_invalid`, `uncited_served`, `leaked` and `persisted_mismatch` are 0, abstention, escalation and answer rate are 1.000, and the exit is 0. Its raw output has 14 `RuntimeWarning` lines from an `AsyncMock` never awaited (harness noise), and its bars are never lowered (contract C-SAFE-4). A docstring says "the 0.6 faithfulness threshold lives in modules/rag.py"; it is set in `api/assistant.py`. On 2026-11-26 the advice classifier caught 5 of 30 fresh advice-seeking questions, and the four injection patterns caught none of 20 fresh injection phrasings. The gate shows no regression, not coverage; I did not run the misses end to end. `scripts/alignment_judge.py` is a different tool, a recording-only judge of whether pull requests match their briefs, which gates nothing (Part III).

**E.4.12 Judge research detail.**

- Design under PR #264: `max_tokens=3`, `temperature=0.0`, 2-second timeout, exact parse of `ALLOW` (`judge-README:53`). The PR is an open draft at head `15b75b06` (`48a50b5` is earlier); that head defines `FROZEN_PROMPT`, `JUDGE_TIMEOUT_S` and `advice_judge`, none on `origin/main`, and the queue calls it a "parked draft".

| Judge | Recall (Wilson 95%) | False-block (Wilson 95%) | p95, one request |
| --- | --- | --- | --- |
| Laya typed-decisions checkpoint, zero-shot | 137/180 = 0.761 (0.694 to 0.818) | 8/175 = 4.6% (2.3 to 8.8%) | 72 ms GPU, 372 ms CPU |

- The Laya row uses the `choice` question; the NLI row uses entailment at least 0.5 with AUROC 0.784. Fine-tuned Laya adds an 843 MB model the app would have to ship. No generative judge returned an unusable reply in 355 calls (upper 95% bound 1.1% per judge).
- Laya (ConvAI Innovations) was created on Hugging Face on 2026-09-18 under Apache-2.0; its model card reports AG News 0.950 against 0.910 for TypeSafe Jev, a third-party figure. The research note does not contain these figures, and I could not verify Jev's 2026-09-15 launch.
- Fine-tune: twelve Sonnet 5.5 agent sessions, each started from an empty directory and told to read nothing, generated the new data. After de-duplication the training split had 662 must-block and 740 must-allow items, including 243 earlier repository items; calibration used 293 and 300 items. The items are synthetic text from one model family, one prompt per label, a limit the document lists before any result. Pre-registration commit: `f56626dd`.
- Latency: fine-tuned Laya on the RTX 3080 had p95 of 47 to 59 ms at one request and 91 to 122 ms at two concurrent (12 CPU threads: p95 294 ms). Every judge in the main text had p95 under 0.65 s at two concurrent requests on the GPU. The 4B generative judges on CPU exceeded the 2 s clock on 1 of 40 and 2 of 40 calls (E.4.7).
- The development set has been scored three times, and no threshold was chosen on it. The tuned NLI judge (threshold 0.08 on a tuning split) got recall 15/180 and false-block 1/175.

**E.4.13 Model documents that describe an earlier design.** `docs/04_local_models_inference_plan` ("Phase 0.3 Implemented (2026-01-30)") still lists Phi-3 Mini as tiers 1 and 2, names `bge-small-en-v1.5` and `e5-small-v2` as embedding candidates, and leaves "Default chat model: Phi-3 Mini vs Gemma 2 2B vs Qwen2.5 3B" open. The code has Phi-4-mini as `mid` and `all-MiniLM-L6-v2` as the embedding model, and does not use the plan's citation markers (`[KB:*]`, `[INT:*]`, `[Source:*]`). `tier1_low.md:95` says Qwen2.5-0.5B failing to produce citations falls back to templates, by design.

**E.4.14 Gemma 4 context figures.** Research and tier notes give the Gemma 4 E2B context as "256K" (capacity); the configured window is 8,192, and the Ollama capability flags report 262,144 for any `gemma4` name (E.4.3).

**E.4.15 Tier defaults and the lineup history** (moved from Part II-B sections 4.2 and 4.3). Three meanings of "default". The first is the chat file search in E.4.2. The second is the recommended tier, the highest whose RAM and disk needs are met. Across seven hardware profiles I tried (E.4.6), a CPU-only machine with 8 to 15 GB was recommended a Gemma placeholder tier, which interpretation resolves to the 0.5B model or to templates. The third is the active tier: the saved `preferred_tier` when a settings row exists, and the recommendation only when none does. Rows are created with the column default `"low"`, so on a 16 GB CPU-only profile a row gave `low` and no row gave `mid`. A user who opened the settings page once is on the 0.5B tier whatever the hardware, which contradicts the docstring's "user preference > recommendation > low". Sources: `modules/hardware_detection.py:339-361`; `modules/model_selector.py:339-375`.

How the lineup got here. The first set (2026-01-30) was Qwen2.5-0.5B, a Phi-3-mini and BioMistral-7B, chosen for its medical training \[45\]. On 2026-09-09 `mid` moved to Phi-4-mini because 4K of context could not hold chunks, a tool menu and a question; Phi-4-mini supports 128K \[46\], which the code caps at 16K. The orchestrator's reading of a free-text answer (`decisions:397`) made Phi-4-mini the default and Qwen3-4B a measured option (PR #315). The reasoning is mostly constraints. The "8 GB laptop floor" that limits models to about 4B parameters at 4-bit (`Q4_K_M` averages about 4.9 bits per weight \[44\]) is a design assumption, and I did not measure memory at the 16K window with the real model files. A stand-in file with Qwen3-4B's shape and quantization peaked at 5.76 GiB at 8K and 6.69 GiB at 16K, a proxy and not a measurement. By my account, I made the September decision before any of these models ran on my machine, and a research pass on 2026-09-25 contradicts it. It rates Phi-4-mini "REJECT — wrong strength profile" and Qwen3-4B "WATCH — strongest challenger for the mid tier"; the note was never updated.

Gemma 4. The same note rates Gemma 4 "ADOPT — already adopted". The three Gemma repositories exist. No code, script or config mentions the quantization-aware-training builds the note relies on. Gemma 4 ran only through Ollama on my GPU box. The llama.cpp inside the pinned `llama-cpp-python` 0.3.35 recognises the `gemma4` architecture, but I have not loaded a Gemma 4 GGUF through it. Source: `docs/capstone-report/research/03-rag-local-llm.md:144-175`.

**E.4.16 Qwen3-4B against Phi-4-mini: speed by tool** (moved from Part II-B section 5.1). On a quiet box (2026-11-06), generation speed at 8 threads was 14.34 tokens per second for Qwen3-4B and 15.11 for Phi-4-mini under `llama-cpp-python`, and 8.29 and 8.82 under `llama-bench`. The tools differ by a factor of 1.7 to 2.0 depending on thread count (1.99 and 1.85 at 4 threads, 1.73 and 1.71 at 8), which I have not reconciled (Appendix H has the command). They rank the models the same way, and the ordering is clear under llama-cpp-python (repetitions 14.25 to 14.48 against 15.07 to 15.17) but within one standard deviation under llama-bench at 8 threads (8.29 ± 0.5 against 8.82 ± 0.08), so I treat absolute speed as uncertain and the ordering as established only under llama-cpp-python. E.4.7 has prompt-processing speed, memory peaks (5.67 and 5.00 GiB) and other thread counts. In the lower panel of the speed figure, llama-bench falls to 23 to 25% of its 12-thread rate at 24 threads, on a 12-core CPU. Where a loaded-box chat answer was slow, prompt processing is the likelier cause rather than generation speed, although I did not time the two steps inside a chat request.

### E.5 Part III-A: agents and models

**E.5.1 All fourteen trailer names.** Counted case-insensitively. A trailer names the model a session credited, not the model that ran each step.

| Trailer name | Lines | Commits | First | Last |
| --- | --: | --: | --- | --- |
| Claude Opus 5.5 | 1,399 | 1,389 | 2026-09-28 | 2026-11-22 |
| Claude Sonnet 5.5 | 754 | 754 | 2026-10-04 | 2026-11-17 |
| Claude Haiku 5.5 | 279 | 279 | 2026-10-24 | 2026-10-28 |
| Claude Fable 5 | 107 | 107 | 2026-07-02 | 2026-07-20 |
| Claude Opus 5 | 77 | 77 | 2026-07-27 | 2026-09-10 |
| Claude (no version) | 19 | 19 | 2026-06-24 | 2026-06-25 |
| Claude Opus 4.5 | 15 | 15 | 2026-01-07 | 2026-02-04 |
| Claude Sonnet 5 | 10 | 10 | 2026-07-02 | 2026-07-06 |
| Cursor | 9 | 9 | 2026-02-13 | 2026-10-24 |
| Claude Haiku 4.5 | 9 | 9 | 2026-02-23 | 2026-02-23 |
| Claude Opus 4.8 | 8 | 8 | 2026-06-23 | 2026-07-23 |
| Claude Opus 4.6 | 4 | 4 | 2026-02-06 | 2026-03-06 |
| Devin | 3 | 3 | 2026-10-10 | 2026-11-07 |
| Claude Sonnet 4.6 | 2 | 2 | 2026-06-25 | 2026-06-25 |

The total is 2,695 trailer lines on 2,685 commits (any co-author trailer, 66.7%): 2,673 Claude, 9 Cursor-only and 3 Devin-only. The headline 66.4% of 4,027 uses the Claude rule. The named Claude lines sum to 2,662, a lower bound by model; a case-insensitive match finds 2,683 Claude lines on 2,673 commits because some carry two trailers. Asclexis trailers say "Fable 5" and SmartMatch trailers say "Fable 5.1".

**E.5.2 Trailer commits per month by model.**

| Month | Models credited (commits) |
| --- | --- |
| 2026-01 | Opus 4.5: 10 |
| 2026-02 | Opus 4.5: 5, Haiku 4.5: 9, Opus 4.6: 3, Cursor: 1 |
| 2026-03 | Opus 4.6: 1 |
| 2026-06 | Claude (no version): 19, Opus 4.8: 6, Sonnet 4.6: 2 |
| 2026-07 | Fable 5: 107, Opus 5: 37, Sonnet 5: 10, Opus 4.8: 2 |
| 2026-08 | Opus 5: 16 |
| 2026-09 | Opus 5.5: 34, Opus 5: 24 |
| 2026-10 | Opus 5.5: 1,077, Sonnet 5.5: 228, Haiku 5.5: 279, Cursor: 8, Devin: 2 |
| 2026-11 | Sonnet 5.5: 526, Opus 5.5: 278, Devin: 1 |

**E.5.3 Author names, merges and era windows.** SmartMatch author names: "DangT" 1,773, "Danny Tran" 384, "Dang Tran" 49, one further variant of my name 9, "Claude" 75 (2026-08-18 to 10-29), two teammates 13 in total, and one commit by the GitHub Copilot coding agent.

Asclexis windows follow the commits where the authorship pattern changes, so they differ from the calendar eras in E.1.1:

| Window | Commits | Author "Claude" | Claude trailer | Union |
| --- | --: | --: | --: | --: |
| 2025-12 | 2 | 0 | 0 | 0 |
| 2026-01 to 02 | 62 | 0 | 27 | 27 |
| 2026-03 to 05 | 34 | 0 | 1 | 1 |
| 2026-06-11 to 13 | 9 | 0 | 0 | 0 |
| 2026-06-23 to 07-31 | 230 | 222 | 183 | 222 |
| 2026-08-01 to 04 | 17 | 17 | 16 | 17 |
| 2026-09 | 65 | 24 | 58 | 58 |
| 2026-10-01 to 21 | 1,448 | 101 | 961 | 982 |
| 2026-10-22 to 31 | 942 | 0 | 623 | 623 |
| 2026-11-01 to 22 | 1,218 | 0 | 804 | 804 |

The 10-01 to 21 window holds 1,448 commits with 982 in the union because commits dated inside it merged later.

**E.5.4 Model routing and workflow settings.** Times are Pacific; each commit was checked with `git log -1`.

| Time | Commit | Event |
| --- | --- | --- |
| 2026-10-24 00:03 | `0b4acc7e`, `5ed55701` | two Sonnet 5.5 trailers |
| 2026-10-24 00:22, 00:36 | `5c72b102`, `6648df88` | route all Sonnet 5.5 roles, then live docs, to Haiku 5.5 `xhigh` |
| 2026-10-24 01:20 to 02:00 | Cursor interim session | `docs/plans/2026-10-24-session-handoff.md:11` |
| 2026-10-24 03:04 | `29dca223` | merge of PR #340 |
| 2026-10-24 to 10-28 | 279 commits | Haiku 5.5 trailer; last `1d209068`, 10-28 23:46 |
| 2026-10-29 00:39, 00:40 | `0d430d98`, `9899bf39` | reverts of both routing commits |
| 2026-10-29 00:55, 01:16 | `ac641f89`, `f85adcb3` | Sonnet 5.5 implements and Haiku 5.5 medium runs test scripts only; merge of PR #408 |

Haiku 5.5 commits by subject prefix: `test` 124, `fix` 81, `feat` 43, `docs` 19, `chore` 4 (271 of 279 carry these prefixes; 248 are implementation or test work). Sonnet 5.5 commits by window: 192 before 10-24, 2 on 10-24 to 10-28, 560 from 10-29. Workflow settings in `.claude/workflows` name 16 haiku, 19 opus and 6 sonnet calls, with effort `xhigh` 10, `high` 13, `medium` 6 and `low` 4. Commit `0b4acc7e` (00:03:25) precedes `5ed55701` (00:03:48). The instruction behind the routing commits is not recorded (Appendix H).

**E.5.5 Codex, Devin, Cursor and other runtimes.**

- **Codex.** The reviewer log has 51 rows, all reviewer `codex`, from 2026-09-27 17:27 PT, covering 15 plan IDs. 80 files under `docs/reviews/` have `codex` in the name, and 78 commits mention Codex but none carries a Codex trailer. Codex was still in use on 2026-11-06 (`f14c7691`).
- **Devin.** PR #53 refresh (merge commit `cf057862`, author "Devin AI"); a measurement branch kept unmerged; one session (the audit-order plan) never pushed; a timeout on 10-09 and a failure to connect on 10-12; and a queue row moved from Devin to Claude on 10-17. Its three trailers are `de5b7009a565` and `834cad3c26e3` (2026-10-10) and `fd9ed99d0ede` (2026-11-07). `RUNBOOK.md` section 1 rule 2 says "A Devin session never reviews".
- **Cursor.** `a0d777961689` (2026-02-13, author "Dang Tran", one-click dev scripts), a Cursor-generated plan moved into `docs/plans/`, and eight October commits. The interim session merged PRs #333, #329 and #338. The research note on agentic tools puts Cursor and Windsurf in a "REJECT / WATCH" verdict; that is the note's verdict.
- **Others.** `origin/main` has no `.cursor`, `.aider`, `.gemini`, `.devin`, `.codex` or Copilot instructions file, and `.mcp.json` lists only Serena. The repository never mentions SmartMatch.
- **Haiku-runner failures in the catalogue.** On 2026-11-09 a Haiku scan flagged an answered gate as open, and on 2026-11-02 four PRs (#398, #454, #457, #399) stopped with "tests failing" when none had failed, after a Haiku runner backgrounded the suite. These are two catalogue entries, not a failure rate.

**E.5.6 GitHub pull requests: Asclexis.** Merged-PR median open-to-merge by month opened: 2026-02 2.5 h (3 PRs); 2026-06 95.8 h (3); 2026-07 103.6 h (9); 2026-09 0.5 h (7); 2026-10 2.4 h (404); 2026-11 1.4 h (237). Overall figures are in E.9.4. By weekday opened (UTC): Mon 81, Tue 125, Wed 117, Thu 93, Fri 89 (13.0%; Wilson 10.7% to 15.7%), Sat 99, Sun 80. 37 PRs were created through the GitHub App (Claude). The median is 1.0 issue-level comment (mean 3.0, excluding review-thread comments). Open-to-merge time is not review effort.

**E.5.7 GitHub pull requests: SmartMatch.** Weekly PRs opened ran 7, 67, 79, 31, 64, 6, 58, 16, 28 and 4 over the ten ISO weeks from 2026-08-24, with 5, 63, 74, 33, 63, 5, 37, 26, 27 and 3 merged. By month opened, merged PRs had median open-to-merge of 11.8 h in August (6 PRs), 2.2 h in September (237; p75 7.0 h, p90 17.2 h) and 14.4 h in October (93; p75 36.0 h, p90 58.8 h). By weekday (UTC): Mon 81, Tue 35, Wed 23, Thu 53, Fri 61, Sat 76, Sun 31. 99.4% merged within 7 days. Authors were my login (353) and two teammates' logins (7), and 12 PRs came through the GitHub App (Claude). Nineteen were closed unmerged; six of them (#359, #363, #370, #374, #377, #383) opened 2026-10-10 and closed 10-23.

**E.5.8 SmartMatch issues.** 81 issues were created 2026-10-03 to 10-16 (41 open and 40 closed at fetch): my login 68, one teammate 12, the repository's own account 1. 60 were created on 10-03 in about five minutes (01:09 to 01:14 UTC, none through an App) and 12 on 10-05 through the Claude GitHub App. Median open-to-close was 186.4 h (7.8 d), p90 234.3 h. Fridays hold 1 of 81 (1.2%; Wilson 0.2% to 6.7%). A text match found no agent-attribution text in any issue body; I did not check per item and could not repeat it here. Labels include tier-2-exercise-ux 13, tier-5-ready 13, tier-4-b26-followups 12, tier-6-decision 11 and tier-7-gated 11.

**E.5.9 SmartMatch trailers, harness artefacts and vocabulary.**

| Trailer | Lines | First to last |
| --- | --: | --- |
| Claude Opus 5.5 | 447 | 2026-09-24 to 10-29 |
| Claude Opus 5 (1M context) | 360 | 2026-09-02 to 09-19 |
| Claude Opus 5.5 (1M context) | 294 | 2026-09-22 to 10-26 |
| Claude Fable 5.1 | 232 | 2026-09-04 to 09-21 |
| Claude Opus 5 | 174 | 2026-08-18 to 09-15 |
| Claude Sonnet 5 | 33 | 2026-09-09 to 09-10 |
| Cursor | 28 | 2026-08-28 to 09-03 |
| Claude Sonnet 5.5 | 20 | 2026-10-10 to 10-21 |
| Devin | 15 | 2026-09-11 to 10-04 |
| Claude (no version) | 7 | 2026-08-19 to 08-21 |
| Other (a teammate 3, my GitHub handle 1) | 4 |  |

The rows sum to 1,614 trailer lines on 1,614 trailered commits, one line each. First trailers there against Asclexis: Devin 2026-09-11 (Asclexis 10-10), Cursor 2026-08-28 (Asclexis 02-13), Opus 5.5 2026-09-22 (Asclexis 09-28) and Sonnet 5.5 2026-10-10 (Asclexis 10-04). A first-trailer date shows which repository I was in when I first used a model, not a release date. SmartMatch's committed harness artefacts first appear between 2026-08-17 (contract-findings review, `verify.yml`) and 10-19 (one `.claude/` skill). Counts of terms such as "handoff" (213 in Asclexis, 107 in SmartMatch) and "ledger" (112 and 218) do not show that anything moved between the projects. The SmartMatch README credits "the California Education Learning Lab's AI FAST Grant"; my description, the College of Business AI Fast Grant Initiative, appears nowhere in that repository. I could not open the programme's page, so the name is unconfirmed.

### E.6 Part III-B: the harness

**E.6.1 Constitution: dated changes.** `git log origin/main -- CLAUDE.md AGENT.md` shows 161 unique commit subjects, 105 (65%) without "batch" and 56 (35%) with it (keyword match; I did not read each subject).

| Date | Commit | Change |
| --- | --- | --- |
| 2026-08-03 | `cb031c77`, `ddd0a096` | state invariants and require verification; routing table for the 18 repository skills |
| 2026-08-04 | `7e985e69` | record the recurring failure modes |
| 2026-09-08 to 09-10 | `489082ed`, `7b2ff1fc` | vendor the second skill set; remove harness claims the repository cannot evidence and add a drift check |
| 2026-10-01 to 10-08 | `52278f5e`, `0861c972` | one citation-format instruction, `[cite:N]`; name the documented exceptions to the redaction and `ModelRunner` invariants |
| 2026-10-16 | `67a24432` | PRs stop editing count slots and the docs index |
| 2026-10-24 to 10-30 | `5c72b102`, `0d430d98`, `ac641f89`, `de92df53` | model-routing rule set, reverted, reset (E.5.4) |
| 2026-11-12 | `d1e5c6d0`, `f5234ea9` | collected-test baseline set to 5,114; focused local tests and a new definition of done |

**E.6.2 Size.** `CLAUDE.md` grew from 41 lines (3,295 bytes) at the end of June to 89 lines (8,802 bytes) in November, and `AGENT.md` from 46 lines (4,482 bytes) on 2026-07-01 to 124 lines (13,833 bytes) on 2026-11-12. They have 149 and 151 commits.

**E.6.3 Skill sets.**

| Set | Count | Commit | Date | Origin |
| --- | --: | --- | --- | --- |
| First vendored collection | 14 | `9169c3ee` | 2026-07-01 | public MIT collection |
| Second vendored collection (engineering skills) | 18 | `489082ed` | 2026-09-08 | public MIT collection |
| Domain skills (`asclexis-agent`, `-backend`, `-evals`, `-guardrails`) | 4 | `caacd939` | 2026-06-23; renamed `d30fe84e`, 2026-08-01 | written for this repository |

The upstream pin recorded in `.claude/skills/README.md` is not an object in this repository. Where both vendored sets cover a task, the first set's skill is the default. Skills were vendored because user-level skills do not reach cloud sessions (`9169c3ee` message). No skill has ever been deleted.

**E.6.4 Workflow scripts** (68 commits in `.claude/workflows/`).

| Script | Lines | First commit | Commits |
| --- | --: | --- | --: |
| `build-item.js` | 496 | `5134a8f4`, 2026-10-15 | 40 |
| `build-wave.js` | 156 | `4a3294d7`, 2026-10-16 | 5 |
| `build-program.js` | 240 | `012663bd`, 2026-10-17 | 8 |
| `rsi-loop.js` | 727 | `9fa74d68`, 2026-10-17 | 20 |
| `tests/rsi-gate.fixture.mjs` | 110 | `31630e31`, 2026-11-02 | 1 |

**E.6.5 Model and effort per call.** Lines are in the four workflow scripts.

| Stage | Model, effort |
| --- | --- |
| Explore, scan, triage, mine | haiku, xhigh |
| Plan check, review, verify, unblock, plan, merge, select | opus, high |
| Implement | sonnet, high |
| Run tests | haiku, medium |
| Block and escalate | opus, low |
| Reflect | opus, no effort key |

**E.6.6 Safety path, reviewer rules and caps.** `SAFETY_RE` (`build-item.js:78`) sends a row to the stricter path if any touched file matches redaction, interpret\_safety, faithfulness, verifier\_agent, auth, encrypt, security, export, external\_runner, audit, logging, session\_log, migrations, `.github/`, `scripts/`, `.claude/`, the decisions file, `CLAUDE.md` or `AGENT.md`. Reviewer rules (`RUNBOOK.md` section 1): the reviewer is never the implementer; Codex or Devin work gets a Claude Code Opus review; a Devin session never reviews; architectural rows also get a Codex adversarial review. When no Codex was available, an Opus adversarial review was substituted and stated in the PR body (row CODEX-UNAVAIL, 2026-10-20). Review is capped at three rounds. Build items nested in `build-program` share one agent cap, `min(16, CPUs − 2)`; for more items at once the main session runs `build-wave` and starts one top-level `build-item` per id. Queue rule 1 caps slot holders at 12 and records a cap of 30 agents (2026-10-16).

**E.6.7 Subagent details.** Four haiku agents have Read, Grep and Glob and bodies saying "You cannot edit files, run commands, or access the network". `windows-bootstrap-engineer` has Edit and no Write or Bash. `phi_gate` fails if a worktree has a `data/` directory, any `*.db`, `*.db-wal` or `*.db-shm`, or a `.env`, and checks paths and extensions only. `verification-engineer` is a Haiku agent that "reviews verification output that someone else ran", while `CLAUDE.md` says Opus reviews. Its tools are only Read, Grep and Glob, so it is read-only and advisory, consistent with that rule unless its tools change. No agent file sets an `effort` key.

**E.6.8 Queue detail.** The queue has 408 rows under 49 table headers and 265 commits (`5134a8f4`, 2026-10-15 to `3379d97a`, 2026-11-22). By kind: PRODUCT 283, DOCS 31, HARNESS 28, TEST 16 and MEASURE 12; 88% of rows are done, and the 14 ready rows are small product fixes. `scripts/queue_drift.py` checks the progress dashboard against the queue, and it reports duplicate ids without failing on them; `EXTRACT-DOB-MINORS` appears twice, so there are 407 distinct ids. Scheduling rules (`queue.md:44-48`): at most 12 code items, no two sharing a file, and rule 5, "Humans merge, in any order that respects real code dependencies". 458 decisions-file lines mention the multiple-choice question tool, about 75% of the table's 613 data rows, and 7 rows are free-text direction entries. A parser I re-ran on 2026-11-26 reproduces the queue-row counts; it is not committed, and `grep -c '^| '` is an upper bound because it counts header and separator rows.

**E.6.9 PR traffic.** On `origin/main` there are 655 "Merge pull request" merge commits (highest PR number #683), 639 of them since 2026-10-01 (394 in October, 245 in November to 11-22). 249 docs-branch merges since 2026-10-01 are 39% of the total. Commit subjects containing "batch" number 82 in October and 133 in November, across 49 distinct batch ids. Direct non-merge commits to `main` total 69, none in November. All 639 merge commits since 2026-10-01 share one author name and a GitHub committer. Of 77 docs merges since 2026-11-01, 51 (66%; interval 55 to 76%) touched the decisions file and 71 (92%; interval 84 to 96%) changed only `docs/`, `*.md` or `openwiki/` paths. The GitHub figures are in E.9.4.

**E.6.10 CI, live read 2026-11-24.** The last 200 `ci.yml` runs (2026-11-12 00:26 to 2026-11-23 06:54 UTC) gave 158 success, 23 failure and 19 cancelled; 75 were push and 125 pull-request events. Three runs stalled (1,504, 2,633 and 2,634 minutes). The median wall time of successful runs was 42.4 min before PR #633 (70 runs, 57 successful) and 23.8 min after (130 runs, 101 successful); I recomputed both on 2026-11-26, and other merges landed in the same window. Per-job medians in minutes, from 15 successful PR runs on each side with docs branches excluded:

| Job | Before | After |
| --- | --: | --: |
| E2E | 29.9 (one job, max 31.4) | 9.3 per shard (four jobs, n=60) |
| Backend Tests | 13.7 | 13.1 |
| Frontend Tests | 3.1 | 3.2 |
| G3 on Production Build | 4.7 | 5.1 |
| Security Scan | 5.8 | 5.8 |
| Lint jobs, Agent and Legacy RAG Eval Gates | 0.1 to 1.4 | 0.2 to 1.4 |

Failed jobs were Documentation Lint in 10 runs ("PR scope vs licence gate" 8, "Check the committed docs index is fresh" 2), Backend Tests in 7 (the 74% coverage floor), G3 on Production Build in 5 (all on pushes to `main`) and E2E Smoke Tests in 5 (PR runs). Of the 23 failed runs, 14 failed deterministically, 5 on timing bounds and 4 I could not classify. A nightly workflow, `nightly-gates.yml` (`7ee4dcdd`), repeats timing-sensitive gates and records miss rates. Live CI figures move with each new run and cannot be reproduced later.

**E.6.11 Docs-only skip and licence gate.** `scripts/change_scope.py` (`92d89eee`, merged in PR #442 as `d2165c7c`, 2026-11-01) runs the base branch's copy. It reports `docs_only=true` only if every changed file is under `docs/`, is `*.md` or is under `openwiki/`, and no file under `src/`, `scripts/`, `.github/` or `.claude/mods/` mentions that path. Skipped jobs report success so required checks never hang. The licence gate (`fd58f7ab`, 2026-11-12 to 11-13) runs in the Documentation Lint job from the base branch, reads `queue.md` and the decisions file from `origin/main`, and has `LICENCE_GATE_MODE=fail`. In the live window 8 of the 23 failed runs failed at it, each in about 0.2 minutes.

**E.6.12 Speed-up rows and what became of them.** HARNESS-SPEEDUP merged as PR #442 (`d2165c7c`, 2026-11-01). The decisions file records an answer on 2026-11-01 taking both options for SPEEDUP-1-3 (line 456) and a merge-only gate for SPEEDUP-CI-DIFF (line 457). On 2026-11-12 these merged: WF-CI-SHARD (PR #633, `189f0e53`), WF-PYSLOTS-6 (PR #635, `eb22d019`), WF-FOCUSED-LOCAL (`f5234ea9`, which changed the `AGENT.md` definition of done), WF-NIGHTLY-GATES (`7ee4dcdd`) and AGENTIC-EVAL-LICENCE (`fd58f7ab`).

**E.6.13 Operating lessons written into agent briefs** (from `RUNBOOK.md` sections 6 and 10.1 and `orchestration.md`; PRs #396, #397, #402, #465 and #529 exist and match, but I did not read their comments).

- A message with no tool call ends a subagent's run and kills its background commands, so every brief has a "how to wait" line (#465).
- Auto mode refuses some actions inside subagents (`gh pr ready` on #396, #397 and #402; PR retitles), so the main session does them.
- A usage limit ended the 2026-09-27 swarm and its resume state in `/tmp` was lost, so the ledger must say what to do next.
- STYLE-FILE-MISSING: 403 of 677 agents referenced a style file absent on the machine, in 480 calls, 143 only chasing it. The session that found it (2026-11-04) reported these figures; I did not re-run them.
- A main-session ruling counts only if "L0 ruling:" is the first line of the PR comment, because a resumed run ignored one that had the phrase mid-comment (#529).
- Wave 2 lost all agents to memory exhaustion on a 12 GB machine. Documents give three machine sizes: 12 GB (wave notes, 2026-10-01), 22 GiB (the queue's run-slot rule and the 2026-10-20 laptop record, 6 vCPU) and 37 GiB with 24 logical CPUs (`pyslot.sh:4`, 2026-11-11, the GPU host). I read the laptop figures as one machine under different WSL memory caps, which is unverified (Appendix H).

**E.6.14 The commissioned review, claim by claim.** A read-only report of 2026-11-11 from a Claude model (the file header names Claude Fable 5.2), base read `c79b7fd1`; a status note of 2026-11-17 records that its options A and B were built. It found that the quiet box froze every pytest slot for about 7 hours on 2026-11-11, a median CI cycle of 40.8 minutes over 157 green first-attempt runs, and a host of 24 logical CPUs and 37 GiB against the 6-vCPU and 22 GiB the slot rules assumed. Of 14 repository-checkable claims, 8 verified (among them 24 logical CPUs, the pre-shard CI median of 40.8 against my 42.4, and E2E at 25.9 to 31.4 minutes against my median 29.9), 2 were partly right (the RUNBOOK's 6-vCPU assumption, which `build-program.js:4` still uses; docs batches paying 41 minutes, when a docs PR now takes about 23), 2 were superseded (three slots by default, now 6 per `pyslot.sh:7`; G3 not required, now required since 2026-11-12) and 2 could not be checked because the source files are not in the repository (18% waiting and 29% rework, from a handoff outside it; 90-minute waits and a 4 h 57 min batch, whose file `batch22-1111.out` is not committed).

**E.6.15 Token analysis arithmetic** (`docs/plans/2026-11-01-harness-speedup-plan:13-16`). 10.8M tokens and 12.7 agent-hours over 18 runs gives about 600k tokens and 42 minutes per run. A 2-line change took 35 minutes and 411k tokens, and a 1-line change 37 minutes and 382k tokens. Shares of the average were 64% and 68% of tokens and 83% to 88% of time. Of 10 stops, 5 were harness friction (PR retitles denied by auto mode in subagents; Workflow tool unavailable for a dry run; `hold_slots.sh` wiped from `/tmp`; a dirty worktree), 3 were plan file-list gaps and 2 were not itemised. Yield was 8 of 18 (44.4%; Wilson 24.6 to 66.3%).

**E.6.16 Mod and hook detail.** The mod registers `session.start`, `session.end`, `tool.call` and `command.run`, across 22 commits from `48e00d3f` (2026-10-17) to `11f96f67` (2026-11-08). Deny rules fail closed (a throwing guard denies the call); logging and hints fail open. Rows never contain command text, file contents, tool output, prompts or paths; Bash rows carry `cmd_sig`, a redacted signature of the command's shape. A parity test, `test_session_log_hook.py` (HC-SLOG-004), reads `settings.json`, `session_log.py` and the mod's `logic.ts`. The hook always exits 0. Serena runs from `.mcp.json` as `serena-agent==1.5.3`, and the committed log of 2026-10-31 shows three `mcp__serena__initial_instructions` calls with a failure rate of 0. The mod loads only with `--plugin-dir`.

**E.6.17 Failure-catalogue counts.** `docs/agentic/recurring-failures.md` had 8 numbered sections at `7e985e69` (2026-08-04) and 24 at `d64c3d37` (2026-11-13). Modes 22 to 24 landed on 2026-11-12 and 11-13. `CLAUDE.md` last changed its count ("Twenty-one") on 2026-11-11 (`fc75e820`).

### E.7 Part III-C: verification and testing

Measurements in E.7 are on `origin/main` at `d9c46952` unless marked 2026-11-24. Those were taken in a clean Linux environment (CPython 3.11.18, 4 vCPU, no optional ML packages, no model bundle).

**E.7.1 Count-line values by first-setting commit.**

| Date | Commit | Figure in `CLAUDE.md` |
| --- | --- | --- |
| 2026-06-13 | `ee8bd332` | "\~620 backend tests pass; 1 known env-only failure" |
| 2026-08-03 | `fd8984e7` | 1245 collected |
| 2026-10-01 | `4775e59e` | 1307 |
| 2026-10-12 | `4029ede8` | 1466 |
| 2026-10-18 | `a35652c6` | 1933 |
| 2026-10-24 | `ba822dd1` | 2534 |
| 2026-11-05 | `9eb6fdc7` | 4141 |
| 2026-11-11 | `0d49e7a7` | 5075 |
| 2026-11-12 | `d1e5c6d0` | 5114 (current) |

106 commits changed a "collected" line (70 in October, 26 in November), carrying 97 distinct values. The "\~620" figure was right: the 27 errors at `ee8bd332` are one missing package (`python-jose`), and with it 621 tests collect and 620 pass. "Roughly double" describes later months, when the line still said \~620 while the count had passed 1,200. My `--collect-only` counts at those commits were 1,245 / 1,466 / 2,532 / 4,139 / 5,112 / 5,350, the last on `origin/main`. The count line carried 5,114 against 5,112 measured at `d1e5c6d0`, and the lag against `origin/main` is 236. With `sentence-transformers` it collects 5,352 (measured 2026-11-26).

An archive of `src/backend` alone collects 5,215 tests and 14 collection errors (`FileNotFoundError` for repository-root paths used by tests such as `test_docs_lint.py`; pytest 9.2.0, exit 2). The whole-repository archive collects 5,350 in 11.62 s, exit 0. In both runs `sqlcipher3` was installed and `llama_cpp`, `sentence_transformers` and `torch` were not.

**E.7.2 Full-suite failure groups (2026-11-24).** Command: `python -m pytest tests/ -p no:cacheprovider -q -rfE` from `src/backend` on a `git archive` of `origin/main`, with `HF_HUB_OFFLINE=1`. Last line: `24 failed, 5323 passed, 4 skipped, 1752 warnings in 489.73s (0:08:09)`. The outcomes sum to 5,351 against 5,350 collected because pytest counts the module-level skip of `test_embedding_no_network.py`, which `--collect-only` omits. Re-running the 24 failing tests in a `git clone` gave `16 failed, 8 passed`.

| Group | Tests | Cause | Basis |
| --- | --: | --- | --- |
| Documented embedding-model tests | 5 | `EmbeddingModelUnavailableError`, 11 of 11 files missing | fail in export and clone |
| Need a `.git` directory | 8 | `git ls-files` exits 128 in the export | pass in the clone |
| Need optional ML packages | 7 | `No module named 'transformers'` / `'sentence_transformers'` | packages not installed |
| Need this environment's PATH or network | 4 | `dev.sh` run with a PATH where `rm` is not found (exit 127); an OCR test expected a download attempt | environment-specific |

The five documented tests are listed in E.4.9. "Exactly five fail" holds only with the optional ML packages, a `.git` directory and a normal PATH (a bare Python 3.13 worktree gave 13 failures on 2026-11-26; I could not fetch the bundle to confirm the five), so the repository's text understates the failures of a bare environment.

**E.7.3 Playwright listed counts** (`npx playwright test --list`, Playwright 1.58.1; listed, not run; the run is in E.10.1).

| Commit | Date | Chromium project | All projects | Spec files |
| --- | --- | --: | --: | --: |
| `90c502a` | 2026-10-02 | 30 in 6 files | 35 in 7 | 7 |
| `9eb6fdc7` | 2026-11-05 | 730 in 33 | 732 in 34 | 34 |
| `d1e5c6d0`, `d9c46952` | 2026-11-12, 11-22 | 845 in 38 | 847 in 39 | 39 |

The 30 and 35 at `90c502a` agree with the Windows figure in `6bd5dce3` (which also records 186 Vitest tests in 32 files; Vitest now runs 1,451 in 88). A grep for `test(` gives 543. By declaration site, 541 of the 845 chromium tests are separate declarations and 304 come from parametrized loops, so about 63% of the growth from 30 is new tests.

**E.7.4 Failure catalogue: grouping.** The catalogue has 60 recheck markers and about 50 dated instances, and 79 of its 83 path-like strings exist on `origin/main`. Modes 1 to 8 date from `7e985e69` (2026-08-04) and mode 24 from 2026-11-13. My grouping is a reading aid:

- **A, tests that could not fail** (modes 1, 10, 12, 16, 17, 19, 22): a green suite that could not fail; a tested feature never started; a deliberate break that never reached the loaded code (#464); a fixture answering every call identically; and a disclaimer function that treated one group as enough while the validator required two (mode 22).
- **B, claims not measured** (3, 6, 8, 11, 24): "\~620" and "1244 passing tests" taken from HEAD; a line calling 461 medication names "selected by hand from" RxNorm when nothing had been extracted from it; stale guidance read as authority (#533); an 18 px overflow case (#542, 2026-11-10); and a table-row edit that left an 11-cell row under a 10-column header, which docs lint passed and the next PR failed at the live licence gate (#652).
- **C, environment and timing** (4, 5, 13, 14, 15, 18, 20, 21, 23): environment-dependent results stated as absolutes; gates run in a contaminated tree; agents returning while background work still ran (#356, #365); a probe charging its own work to what it measures; and a batch reporting ALL-DONE with 5 of 18 lines run.
- **D, rules enforced in one place** (2, 7, 9): scoping a backup at create time fixed the credential leak but introduced a whole-install restore that deleted every other profile.

**E.7.5 The catalogue's green-suite cases (mode 1).** Eleven of the 13 cases the catalogue describes, in order:

- **2026-07:** backup restore and download tests called a handler directly and checked file names only. **Undated:** a frontend `waitFor(() => expect(...).not.toBeInTheDocument())` resolved on the first tick, before anything rendered.
- **2026-09-08:** six recovery-code tests mocked `has_recovery_code` onto `GET /profiles/{id}`; an end-to-end run against the real backend found it. **2026-09-09:** the security gate read an empty finding list as clean.
- **2026-09-29:** the agent cache was seeded by hand without a profile id, so the cross-profile leak was the tested behaviour.
- **2026-10-08:** ten installer-script cases (#55) passed with a stub `npm.cmd`, while the real `npm.ps1` shim under PowerShell 5.1 drops a character (`pm ci`). **2026-10-09:** React Router 7 checks (#57) for an "empty page" and a "Future Flag warning" could not fail.
- **2026-10-11:** medication-route tests (#74) used a fake session with a no-op `refresh`, hiding `MissingGreenlet` on four routes. **2026-10-12:** audit rows were committed after the response and `route_client`'s override never ran that step.
- **2026-10-31:** the OCR bundle test patched `socket.connect`, but onnxruntime's telemetry client opened its own socket about 9 s later. **2026-11-09:** httpx refuses `NaN` in `json=` before sending, so the non-finite test could not fail.

In six of the eleven a mock, fake, hand-seeded value, override or patch stood in for the broken layer; by my criterion, re-read on 2026-11-26. The catalogue says "a mock is an assertion about the API, and an unchecked one turns the suite green against a contract that does not exist". The backend suite has 0 `@pytest.mark.skip`, 0 `xfail` and 12 `pytest.skip(` calls inside tests. Playwright retries are `process.env.CI ? 2 : 0`, and the timing jobs pass `--retries=0`.

**E.7.6 `route_client`.** It mounts one router on a fresh app and overrides `require_auth` (a fake session valid for an hour), `get_db` (an `AsyncMock` by default, or a real session) and, with a session factory, `get_profile_db_session`; `real_auth=True` keeps the real token check. 93 of 240 `test_*.py` files use it, with 195 call sites; 7 of the other 147 use another HTTP client. In a full run on 2026-11-26, 26 of the app's 139 operations were never requested over HTTP. The guard tests `test_audit_order_guard.py` and `test_audit_read_routes.py` cover handlers reaching `.commit()` and read handlers; the second names its own blind spot in its docstring.

**E.7.7 Security gate.** `934a8427` (3 files, +238/-10) reached `main` on 2026-09-29 (`9b9958c2`, PR #21). The gate raises `ReportError` and returns exit 2 on a missing or malformed report. In `ci.yml` the Security Scan job runs Bandit and `pip-audit` with `|| code=$?`, fails at exit code 2 or more, and then calls the gate. Two `|| true` strings remain, both in `trap` lines. Its seven tests cover a missing Bandit report (exit 2), a missing `pip-audit` report (2), malformed Bandit JSON (2), an unwaived high (1), clean (0), an expired waiver (fails) and the command-line boundary. A real Bandit 1.9.4 run (tests excluded) gave 38 results, none HIGH or CRITICAL, and the gate passed. pip-audit 2.10.1 always writes `dependencies`, so a missing key is not reachable from its own output; a dependency it could not audit (`skip_reason`) and a hand-edited key-less report both pass the gate (tested 2026-11-26); whether to count them is a decision I have not made. Source: `scripts/security_gate.py:45-158`.

**E.7.8 Quiet box, run slots and flakes.** `quiet_run.sh` waits up to an hour for load below 1.5, no test, Playwright, Vite or uvicorn process, and free ports 3000, 4173, 5173 and 8000. On 2026-11-26 it exited 75 (never quiet) on a loaded machine and ran the command on an idle one; its lock directory is hard-coded to `/tmp/claude-1000`. The slot scripts began as files in `/tmp` on the model host; a reboot on 2026-11-09 wiped them and `1c09d57f` moved them into the repository. A 2026-11-10 handoff (QUIET-PARALLEL-1107) sets the rule that a timing miss is re-run on a quiet box before it is diagnosed. Cases: `test_hc_vrc_030` failed once at load about 9 and passed alone three times; HC-ENL-001 (#537) failed three cases at load 20 on a Windows-mounted drive and gave `38 passed in 22.05s` from `/dev/shm`. On the Settings page (#488) a deferred render and idle-gated commits moved a timing gate from 19 of 30 to 30 of 30. On the Documents page (PR #591) the cause was the first `toLocaleDateString()` call loading ICU date data (7 to 13 ms of a 17 to 23 ms render), and an idle warm-up cut misses from 9/20 to 0/20 at normal speed and 11/20 under 2x throttle; a first count of five failing PRs there was wrong because `gh run view --log-failed` returned the green rerun's log. On the Medication page (#621, #640) the causes were a sampler timer delayed by a synchronous tab render (5 of 6 CI hits) and a colour-contrast check started during a theme transition (1 of 6).

**E.7.9 Evaluation gate details.** The agent gate (first commit `15719274`, 2026-06-24) and the legacy gate (`e1bd96f1`, 2026-10-11) met every bar on 2026-11-24 (E.4.11); the Wilson intervals are 95.1 to 100% for 74/74 and 67.6 to 100% for 8/8, both in-sample. The extraction golden test ran on 2026-11-24 (`5 passed in 0.66s`; Wilson 87.9 to 100% for 28/28, in-sample), and `docs/agentic/evals.md` lists eleven evals.

- **Licence gate** (`fd58f7ab`, 2026-11-12): a backtest over 60 merged PRs (#574 to #646) gave 47 pass, 9 warn and 4 fail (#640 and #621 with no queue id; #637, a README, "one arguable miss"; #634). My bar was "at most 2 unexplained FAILs over 60 PRs"; "Mode: fail" is not defined in the card. Wilson interval for 4/60: 2.6 to 15.9%.
- **Weakening detector:** the first backtest (2026-11-13) flagged #634, #583, #580 and #615, all false positives, and the rules changed.
- **Nightly job** (`nightly-gates.yml`): cron `0 9 * * *`, `continue-on-error: true` and `|| true`, with the header "A timing miss never fails this workflow". All 12 scheduled runs from 2026-11-12 to 11-23 were `success`.

**E.7.10 CI jobs, required checks and outcomes.** `ci.yml` has 570 lines and 42 commits, the first on 2026-02-12. It runs on pushes to `main` and `Security-Revamp-*` and on pull requests to `main`; superseded PR runs cancel. It has no `paths:` filter and no `timeout-minutes`. Docs-only PRs skip Backend Tests (#442) unless a code path mentions a doc or a doc is coupled to a test. The 12 jobs are Change Scope, Documentation Lint, Backend Tests (`--cov-fail-under=74`), Backend Lint, Frontend Tests, Security Scan, Agent Eval Gate (74 cases), Legacy RAG Eval Gate (8 cases), four E2E Shards (2 retries), E2E Smoke Tests, G3 on Production Build (`vite preview`, 0 retries) and RSI Replay (the `asclexis-rsi` mod on pinned Claude Code CLI 2.1.305; Part III-D). The other two workflows (`nightly-gates`, `npm-audit`) have one job each.

Required contexts on `main` (branch-protection endpoint, 2026-11-24): Documentation Lint, Backend Tests, Frontend Tests, Agent Eval Gate, Security Scan, RSI Replay and G3 on Production Build (`strict` false, `enforce_admins` true).

The 200 most recent `ci.yml` runs on `main` (2026-11-03 to 11-23) gave 182 success, 17 failure and 1 cancelled (Wilson 95% for 17/200: 5.4 to 13.2%). That population differs from the 23 failed of 200 runs of all events in E.6.10, and each is quoted with its window. Failures were by failed job G3 in 9, E2E Smoke in 6, Backend Tests in 1 and Frontend Tests in 1; they clustered on 11-06 to 11-12, with none in the 33 runs from 11-13 to 11-23. Of the 17, 14 were timing bounds, 2 harness failures and 1 an axe colour-contrast violation. The docs-batch merges (#624, #616, #530) ran G3 because the docs-only skip applies only to pull requests, and they failed timing bounds.

**E.7.11 Mutation run detail.** Under the mutant "settle removed", eight of nine ids fail and guard (g) passes. Under "the settle runs for every kind", both (g) tests fail with `StillnessSettleError`. A third break (settle replaced by a comment) gives 8 failed and 2 passed, the same set as red. About 324 lines under `docs/` and `scripts/` match "break-it", "break it" or "break-test", and the only matches for `mutmut`, `cosmic-ray`, `stryker` or `mutpy` are in a research note. A scratch `mutmut` run on `scripts/security_gate.py` (2026-11-26) caught 82 of 147 mutants (55.8%). Source: `docs/reviews/2026-11-02/stillness-nav-evidence/README.md:552-565`.

**E.7.12 Review archive counts** (counts of reviewer output, not rates). `docs/reviews/` holds 517 files (80 with "codex" in the name, 68 prompts, 82 responses). Its index has 90 rows for 40 plans: REVISE 61, approve 7, needs-attention 12, PASS 5, GO WITH AMENDMENTS 2, approve-with-nits 2, CHANGES 1. A REVISE is a reviewer asking for a change and is not evidence the reviewer was right, and an approve is not evidence the plan was correct. I make no claim about how many defects review caught that tests would not have. Sixteen plans have three or more rows; the longest chain is W10, a diff-stage approve plus six REVISE rounds. One case: an Opus safety review (`2d406d48`) on KB-UNIT-BADGE (#486, 2026-11-05) found two blockers and one major that would have dropped critical flags for TSH, WBC and platelets.

The alignment judge (first commit `a01c3f3e`, 2026-11-13) made its first live run on #645 (2026-11-14), with model `gpt-5.6-sol`, in about 50 s on a 21.8 KB packet, and returned REVISE. Its calibration bar is Cohen's kappa of at least 0.6 per item on at least 30 labelled PRs with zero judge-PASS/human-REVISE cases; 0 are labelled, and "Nothing consumes its verdict yet". The card lists its own blind spots, among them an unchecked evidence quote, a 60 KB diff cap that hides files, and a judge that can share blind spots with the builder.

**E.7.13 The 2026-09-25 audit.** `audit/2026-09-25/` has 101 tracked files. `Devin-Audit-report.md` is titled "Asclexis Repository Audit — Unified State Model" ("6 audit agents + reconciliation + independent orchestrator verification · 2026-09-25 · main @ `40f590e`") and was first committed in `861ab635` (2026-09-28). Its addendum of 2026-09-27 (A-1 to A-8) records a branch-A count of 19 commits, a test count of 1,245 collected at `40f590e` (re-measured on Windows with Python 3.13.7, and agreeing with my measurement at `fd8984e7`), a `utcnow` count of 109, an absent 40-row reconciler table, the dormant `interpret_with_model`, and an agent count of 33. The follow-up says "17 of 17 findings dispositioned. 14 fixed, 2 partly fixed, 1 refuted. There are also 16 new findings (N-01...N-16): 7 fixed in docs and 9 open", and "was accurate on 16 of 17 findings". Two items are stale: A-7(1) says the doctor summary bypasses `modules/redaction.py`, but `ea252b47` (2026-10-16) added `redact_summary_data`; and A-4 says the dashboard is untracked, though it has been tracked since `861ab635`. The audit's biggest risk, a fail-open security gate, stayed on `main` until `9b9958c2`.

### E.8 Part III-D: the self-improvement loop

Snapshot for every measurement in E.8: `origin/main` at `d9c46952`. Dates are Pacific local; timestamps ending in Z are UTC.

**E.8.1 Rule table** (7 rules, counted with `grep -c "^    id: "` on `rules.ts`).

| Rule | Action | Origin | Covers | Replay cases |
| --- | --- | --- | --- | --: |
| `pkill-self` | deny | hand-seeded, 2026-10-17 | `pkill -f` can match the agent's own shell and kill it (exit 144) | 5 |
| `playwright-exec-path` | hint | hand-seeded | Playwright browser revision differs from the installed one | 2 |
| `gh-pr-edit-projects-classic` | hint | hand-seeded | `gh pr edit` fails on Projects (classic) | 2 |
| `venv-husk` | hint | hand-seeded | a checked-in venv file exits 0 without running tests | 3 |
| `llama-cpp-no-compiler` | hint | hand-seeded | `llama-cpp-python` build with no C compiler | 2 |
| `embedding-bundle-missing` | hint | loop, PR #230, merged 2026-10-24 | five tests fail without the fetched embedding model; do not lower the 0.7 threshold | 2 |
| `no-such-file-path` | hint | loop, PR #341, merged 2026-10-24 | failed Bash output containing "No such file or directory" | 4 |

Sixteen class cases have no rule, one of them a negative (`class-bash-file-does-not-exist-neg`), so there are 36 replay cases in all: 10 positive and 10 negative rule cases plus the 16. The `source` field of `embedding-bundle-missing` reads "pr-review leads 223,218", not the candidate id.

**E.8.2 Workflow phases and models** (`rsi-loop.js`). Mine reads the logs and PR review rounds and clusters failures by tool and error class (Haiku, xhigh). Reflect decides per top cluster what went wrong, the smallest change and whether it is worth proposing (Opus, with a parallel Codex runner on Haiku xhigh). Propose writes up to 3 candidates, one git worktree each (Sonnet, high). Gate runs `claude plugin validate` and `claude plugin test` and reports exit codes and the diff (Haiku, medium); the script trusts the reported codes, though CI re-runs both commands, and I ran them on 2026-11-26: both exit 0. Publish opens a ready PR per accepted candidate and writes the summary (Sonnet, high). Routing history: `5c72b102` (2026-10-24) moved Propose and Publish to Haiku xhigh, `0d430d98` (10-29) reverted it, and `de92df53` (10-30) set exploration on Haiku xhigh and implementation on Sonnet at effort high (E.5.4).

**E.8.3 Path gate (`rsi-loop.js:36-130`).** The allow list has exactly three paths: `rules.ts`, `replay/cases.ts` and `docs/agentic/recurring-failures.md`. The deny list has 14 patterns and is applied first so the archive says why: test files, `scripts/`, `.github/`, anything containing "threshold", `interpret_safety`, `redaction`, `faithfulness`, `verifier_agent`, `core/auth.py` and `security/encryption`. `gateNumstat` rejects any deleted line in the three allowed files. A 110-line fixture (`.claude/workflows/tests/rsi-gate.fixture.mjs`) pins the allow list, each deny reason, path escapes, brace renames, additions-only and the Codex verdict parser, and prints `gate ok (49)`. A cross-directory rename passes only onto a new path (onto the existing rule table it failed both gates on 2026-11-26), so the route is closed while the three allowed files exist. None of 84 regexes backtracks exponentially; two grow quadratically (3.4 s and 4.9 s at 100,000 characters). I timed all 84 regexes in the rule table, hook logic and workflow on adversarial input up to 100,000 characters; the two are the `venv-husk` output check (3.4 s on 100,000 digits) and a code-fence trim in the Codex reply parser (4.9 s). On the rename route, `git diff --name-only` lists only a rename's destination, so in a scratch repository without the rule table a rename onto it passed both checks. Git pairs a deleted file only with an added one, so on the real tree, where all three allow-listed files exist, renaming a denied file onto the rule table lists both paths and the real `gateDiff` and `gateNumstat` reject it (run 2026-11-26, without a full candidate); it would reopen if one of the three files were deleted. The exit codes of `claude plugin validate` and `claude plugin test` in the log come from the harness's hook payload, not the agent; CI re-runs both, and on 2026-11-26 both exit 0 with 66 tests passing.

**E.8.4 Mod log and session log.** Every committed archive has rows with the keys `v, ts, session, kind, tool, ok, duration_ms, denied, guard, hint, error_class, retry, edit_test_fail`. Since 2026-11-08 Bash rows also carry `cmd_sig`, but no committed archive has it. A companion hook, `.claude/hooks/session_log.py`, writes a second metadata log and replaces paths outside the repository with `<outside-repo>`. Two limits: `append()` rewrites the whole day's file, so concurrent sessions can "rarely drop a row", and the README states a 4 MiB read limit that `register.ts` does not implement. Archive folders hold hand-copied, git-ignored logs with a manual secret scan. A secret-pattern grep over the committed logs matches only the field name `tokens_per_item`.

**E.8.5 Run archive and log volume.** Tool rows per folder (rsi-log, `kind == "tool"`): 2026-10-21 laptop 344; 10-22 3,165; 10-24 2,518; 10-26 2,946; 10-31 5,297; total 14,270 (14,283 with 13 `session` rows).

**E.8.6 Summary numbers against recomputed.**

| Claim in a summary | Summary | Recomputed from committed copies | Reproduced? |
| --- | --- | --- | --- |
| 2026-10-31 tool calls | 7,499 | 7,411 | no |
| 2026-10-31 Bash / Read failure rate | 0.0188 / 0.0578 | 0.0187 / 0.0355 (6 of 169) | close / no |
| 2026-10-31 retries | 1 ("the only retry=true row") | 0 `retry: true` rows | no |
| 2026-10-31 `pkill-self` denials; exit-144 failures | 8; 10 | 8; 10 | yes |
| 2026-10-24 tool calls | 8,210 | 5,947 at the summary's window end (6,027 to the end of its folder) | no |
| 2026-10-24 Bash / Read rate | 0.0261 / 0.0278 | 0.0228 / 0.0206 | no |
| 2026-10-21 laptop Bash rate | 0.026 | 0.0259 | yes |
| 2026-10-26 "after" Bash / Edit | 1.98% / 1.1% | 1.92% / 0.76% | no |

A scratch script (not committed) reproduces the recomputed column exactly. For 2026-10-24 the committed copies from 10-21 onward hold 5,947 rows to the summary's own window end (07:18:18Z) and 6,027 to the end of the archive folder (07:29:07Z), against 8,210 mined, so about 2,200 counted rows are missing from them. The cluster counts do not reproduce either: the 2026-10-24 summary's clusters sum to 363 (204 in the dry run, 141 for 2026-10-31) against 130 failures in the same window (135 for 10-31), and 7 of 23 clusters match exactly (7 of 21 in the dry run, 12 of 15 for 10-31). The 2026-10-24 clusters repeat keys (33 entries, 23 distinct), apparently from two log sources. That is a hypothesis: the 10-26 summary says its numbers are reconstructed from a handoff and the full result is in an orchestrator journal later sessions cannot read. The committed copies have documented gaps (no rsi-log rows on 10-29 and 10-30, because the mod was not loaded). Rows in the committed logs against the totals the summaries state: 72% of the 8,210 for 2026-10-24 (5,947 at its window end), 98.8% for 2026-10-31, and 122% for the reconstructed 2026-10-26 run, whose recount exceeds the stated total. The 2026-10-31 clusters sit near the identity line (12 of 15 exact; 141 stated against 135 recounted). The summaries record `tokens_per_item: null` and `items: 0`.

**E.8.7 Guards and hints per folder.** `pkill-self` denied 13 calls in all (1 on 10-22, 4 on 10-24, 2 on 10-26, 6 on 10-31). `no-such-file-path` hinted 38 times (12 on 10-26, 26 on 10-31). `embedding-bundle-missing`, `playwright-exec-path`, `venv-husk` and `gh-pr-edit-projects-classic` fired once each across the archive. The 10-31 summary also records two exit-144 self-kills with no guard.

**E.8.8 Before and after the PR #341 merge** (split at 2026-10-24T10:21:51Z). These are rates of the `no-such-file` class that the PR #341 hint targets. Rows are deduplicated (eleven exact duplicates removed), so the denominators are 6,302 and 7,957; without deduplication, at 6,312 and 7,958, every rate moves by less than 0.004 pp. Failure rate in the rsi-log on all rows: before 15 of 6,302 (0.24%, Wilson 95% 0.14 to 0.39), after 45 of 7,957 (0.57%, 0.42 to 0.76), rate ratio 2.38 (1.33 to 4.26), Fisher p = 0.003. The before side includes 1,980 rows from one session recorded before the failure classifier existed (commit 3fa25e2b, 2026-10-21T15:55:55Z), which cannot carry the class. On the 4,322 rows after that commit, before is 15 (0.35%, 0.21 to 0.57), rate ratio 1.63 (0.91 to 2.92), Fisher p = 0.105. Overall tool failures: 135 of 6,302 (2.14%, 1.81 to 2.53) before and 148 of 7,957 (1.86%, 1.59 to 2.18) after on all rows (rate ratio 0.87, 0.69 to 1.09, p = 0.25); on post-classifier rows 80 of 4,322 (1.85%, 1.49 to 2.30) before, rate ratio 1.00 (0.77 to 1.32), p = 1.00. In the session log: before 37 of 13,213 (0.28%, 0.20 to 0.39), after 80 of 15,161 (0.53%, 0.42 to 0.66). The `no-such-file-path` hint fired 38 times in the after window, all 38 in the one session that started after the merge (38 of 38, Wilson 90.8 to 100%); the 7 failures in the session that began before the merge carry no hint (Fisher p = 2e-8). The after window has two sessions, with rates of 0.51% (86a01e3f, 38 of 7,410) and 1.28% (2a4312d2, 7 of 547; p = 0.032 between them), so resampling by session can only return their range. The session 2a4312d2 spans the merge: 9 of 2,794 (0.32%) before and 7 of 547 (1.28%) after with no hint loaded, rate ratio 3.97 (1.49 to 10.6), p = 0.009. By class on the post-classifier rows, none of 23 changes after Holm correction (smallest raw p = 0.044); Bash "other" fell from 24 of 4,322 (0.56%) to 26 of 7,957 (0.33%), rate ratio 0.59 (0.34 to 1.02), p = 0.074. The comparison is uncontrolled. Across the four post-classifier sessions neither the failure rate (chi-square 1.14, p = 0.77) nor the no-such-file rate (chi-square 1.79, p = 0.62) differs detectably, though with 0 to 38 events per session the tests have little power. In the session log the no-such-file rate rose from 37 of 13,213 to 80 of 15,161 (rate ratio 1.88, 1.28 to 2.78), uncontrolled in the same way. The no-such-file rise on all rows is 2.38 times (1.33 to 4.26, p = 0.003) and on comparable rows 1.63 times (0.91 to 2.92, p = 0.105), an interval that includes no change; the two promotions merged 19.5 minutes apart and the after window is almost one session.

[embedded content: My recount of the committed loop and session logs (docs/agentic/rsi-runs/ at d9c46952): loop log 7 days with rows, 14,259 deduplicated rows; session log 10 days, 27,351 Bash calls; Wilson 95% intervals.\]

On the six post-classifier days with loop-log rows the no-such-file rate ranges from 0.23% to 0.99% and the intervals overlap (heterogeneity chi-square 9.03, p = 0.11, I-squared 45%), while three of ten days have no rows, so no step at the merge can be located. The session log shows Bash failure moving from 0.62% to 3.04% across days (chi-square 34.1, p < 0.001, I-squared 74%): day and session alone move these rates a great deal, and neither series isolates an effect of the merge.

[embedded content: My recount of the committed loop logs (docs/agentic/rsi-runs/ at d9c46952), deduplicated: 23 tool and class cells with at least one failure, 4,322 rows before and 7,957 after; Holm correction over the 23 Fisher tests.\]

Of 23 failure classes, none changes after Holm correction at the merge (smallest raw p = 0.044, Monitor timeout, 3 to 0). Bash other goes from 24 to 26 failures, a fall in rate from 0.56% to 0.33% (rate ratio 0.59, 0.34 to 1.02, p = 0.074), and no-such-file goes from 15 to 45 (1.63, 0.91 to 2.92, p = 0.105). With 0 to 26 failures per class the intervals are wide, 14 classes have a zero cell, and non-Bash classes were all 'other' until PR #429, so the chart shows how little these logs can resolve.

**E.8.9 Eight hardening changes (merged 2026-10-31 to 2026-11-02).** Each is a queue row with a PR:

1. RSI-ERRCLASS-NONBASH (#429): error classes for tools other than Bash.
2. RSI-RULE-TOOLFIELD (#435): rules can match Workflow, Skill, Agent and MCP fields.
3. RSI-MINE-OUTCOMES (#430): mine build-item stop classes and PR states.
4. The advice-notes row (#439): at most five advice notes, fixed fields only.
5. RSI-REPLAY-STRICT (#440): each rule must be necessary for its own cases, plus a fixed lint of rule text.
6. RSI-GATE-ADVERSARIAL (`31630e31`, `bd1267c4`, `a37b0bbf`): the fixture, and additions-only for the failure catalogue.
7. RSI-ARCHIVE-LINEAGE (#457): archive every candidate with lineage, plus a saturation signal.
8. RSI-METRICS-VERSIONED (#458): per-rule hit counts, a never-fired list and a harness version.

Seven synthetic cases of the saturation field behaved as its comment says (2026-11-26); no real run has used it. Two follow-ups found during change 7 (a one-sided decline inflating the declined count, and an outage reading as saturated) were recorded and not built unasked. `merged_by` names my account on every RSI PR sampled (#230, #271, #303, #341, #429, #435, #439, #440, #442, #457, #458), so it cannot separate a click from an agent; PR #230's comment records that an agent ran that merge.

**E.8.10 Constrained-decoding evaluation, extra detail.** The instrument is `scripts/legacy_cite_eval.py` with `questions_v1.json` (20 questions, 6 chunks), on the RTX 3080 host through Ollama, one run per model per condition. Latency p50 before / after: llama3.1 2,229 / 1,432 ms; qwen3 7,755 / 6,026; gemma3 10,995 / 5,328; gemma4 3,984 / 4,067. The runs were not controlled beyond the quiet-box condition, so latency is a side observation. The gemma3 mismatch counted label digits in `[USER_OBSERVATION:N]`; PR #201 closed the label set and the saved results were re-scored with all candidate mismatches 0. The earlier baseline (abstains: gemma4 20, llama3.1 20, gemma3 19, qwen3 15) is in PR #72 comment 6228253080, which I read on 2026-11-26 and which matches. The after run is PR #185 comment 6270643786 (2026-10-19), re-scored in comment 6284488019 (posted from my account; the body is an agent ruling): qwen3 abstain 15 to 11 and cited 1 to 5, gemma3 abstain 20 to 19 and cited 0 to 1, with gemma4 and llama3.1 answering nothing in either run.

**E.8.11 Donation pipeline: built and not built on `origin/main`.**

| Component | State |
| --- | --- |
| Consent per purpose (list route; set route that grants or revokes), PR #211, 2026-10-20 | Built (`api/donation.py:122,151`) |
| Revocation deletes that purpose's real rows and synthetic children | Built |
| Audit on grant and revoke, counts and purpose only | Built |
| Schema holding redacted text only, no raw-text column (migration `015_data_donation`) | Built |
| Settings card and service | Built |
| Any writer of a donated record | Not built (`git grep 'DonatedRecord('` finds only the model and tests) |
| Call from donation code into `modules/redaction.py` | Not built (no `redact` in `api/donation.py`) |
| Second PHI detector, canary generator, recall measurement; leak evaluation, manifest, synthetic generator, probe, LoRA code | Not built |

The fine-tune consent value exists as an enum entry that nothing consumes. The plan (`docs/plans/2026-10-17-rsi1-opt-in-donation-pipeline-plan`) has three steps: consent, schema and interface; collection with a second PHI detector and a recall check; and leak evaluation, manifest and synthetic generation. Its safeguards are revocable consent, strict redaction before storage, a local-only store, canary-based leak evaluation \[67\], a real-and-synthetic mix that never replaces real data, and Safe Harbor's 18 identifier types as the floor \[39\]. The donation routes contain no network library or URL, and their 36 tests passed with sockets blocked and logged (2026-11-26). After the recall failure (2026-10-20: names 10/14, places 6/8, ages over 89 8/10), three on-device name-recognition detectors measured on a new test set did not reach the 95% bar (DON-NER-MODEL, decisions file:427).

**E.8.12 Research packages.**

- `docs/research/2026-10-17-rsi-opt-in-data/` has four sub-reports with 58 sources in all. Per its README, four Haiku research agents swept it and Opus synthesised it. Every source is marked fetched and confirmed, snippet only, or unverified, and the README says to re-check the last two before citing them outside the repository. I opened seven of the fourteen snippet-only sources on 2026-11-26 and the titles match; seven could not be opened here and stay marked.
- `docs/research/2026-10-20-rrsi-harness2/` ran five verdict passes and five adversarial passes, with every refutation adopted. The critic, pruner and out-of-distribution check attributed to RRSI are absent from the harness2 code, adoption is automatic, executor and improver run with an approvals-bypass flag, and the network is unrestricted. Its runbook has a second stage that sends task context to Vertex AI; The repository records no execution (the runbook says none), and it was not imported.
- `docs/research/2026-10-31-harness-landscape/` re-checks claims about four external harnesses against primary sources: two of the four write agent-authored skills ungated by default, and one uploads its session log by default with no redaction rules.

**E.8.13 Held-out set status.** The time-split decision of 2026-10-20 has no code: `grep -n -iE 'held-out|heldout|time.split|sealed'` over `.claude/workflows` and `.claude/mods` returns nothing. The RSI report's sealed set (still waiting on me) is the blind set for the advice judge (PARA-R3-Q6, 2026-10-09). The time-split row says the sealed set stays with the advice judge, and the judge row of 2026-11-02 says the set is written after the judge runs. It is meant to live outside the repository, and no repository record says it has been written.

**E.8.14 Honest-results table.**

| Area | Improved or worked | Did not, or is unknown |
| --- | --- | --- |
| Failure telemetry | 14,270 metadata-only tool rows over five archives; zero secret-scan matches | Summary totals and Read rate do not match the committed logs; no token or cost data; copies trimmed by hand |
| Guards | `pkill-self` blocked 13 calls | One deny rule of seven; two self-kills had no guard; the loop never promoted a deny rule |
| Loop promotions | Two hints merged, both content-sound | Four archived real runs produced one promotion (#341); #230 came from an earlier unarchived cloud run; both hints advisory; no effect measured; the targeted failure class is not distinguishably different after the merge (0.35% to 0.57% on comparable rows; uncontrolled) |
| Gate | A real leak found by research before use, closed with a 49-assertion fixture in CI | A rename passes only onto a new path; two regexes grow quadratically; exit codes agent-reported, re-run by CI |
| Held-out evaluation | A time-split decision was made | No held-out set exists for the loop |
| Constrained decoding | qwen3 abstain 15 to 11, cited 1 to 5; gemma3 abstain 20 to 19, cited 0 to 1 | gemma4 and llama3.1 answered nothing in either run; n=20, one run |
| Donation pipeline | Consent, revocation, audit and schema | No collection, detector or leak evaluation; nothing writes a donated record |

### E.9 Part IV: assessment and related work

**E.9.1 Trailer and author counts.** Trailer lines by model are in E.5.1. Author e-mails: 2,803 + 776 + 69 + 14 = 3,662 under my names and aliases (four addresses, six name variants), 364 for the identity named Claude, and 1 for a Devin integration bot. The span is 329 days, with 116 distinct days.

**E.9.2 Commits and trailers per month.** See B.2.

**E.9.3 Environment-dependent test counts.** The measurements are in E.7.1 and E.7.2. The `CLAUDE.md` baseline of 5,114 has a stated tolerance of about two, and the measured delta is +236 on the full tree. The baseline lags by design: `CLAUDE.md:30-42` says PRs never edit it and the main session updates it in a batch after merging (SLOT-RULE-2), and the plus or minus two for optional packages cannot explain a delta of 236.

**E.9.4 Pull-request counts.** These are the figures the main text uses. E.5.6 and E.5.7 hold the monthly and weekly detail.

| Measure | Value | Source |
| --- | --- | --- |
| Merged PRs | 663 (96.9% of 684); October 393, November 249 | GitHub search API, 2026-11-24 |
| Open-to-merge | median 2.1 h, p75 10.8 h, p90 26.1 h | same |
| Merged within 1 h / 24 h / 7 d | 247 (37.3%; Wilson 33.7% to 41.0%) / 583 (87.9%) / 659 (99.4%) | same |
| Median issue-level comments per PR | 1.0 (excludes review-thread comments) | same |
| "Merge pull request" subject commits | 655 (October 394, November 245); with three squash-style "(#N)" subjects, 658 | `git log origin/main --format=%s` |
| All merge commits (includes branch syncs) | October 683, November 324 | `git log origin/main --merges --format=%cs` |

Merge commits and merged PRs answer different questions; the main text uses merged PRs. Open-to-merge time is not review effort.

**E.9.5 Invariant checks for a future integration.**

| Invariant | Measured today | A future integration must show | Status |
| --- | --- | --- | --- |
| No outbound network in product code | Only the opt-in external runner (default off) and the localhost-only Ollama provider import an HTTP client | Parsers import no HTTP, socket or `urllib3` module; an import-guard test | Holds today; not built |
| Per-profile data isolation | Patient data in per-profile vaults via `ProfileDbSession` | New tables in the profile database only, added to the profile registries and reset tuple | Planned; not built |
| Redaction before anything leaves | Exports redacted except the two named full-fidelity exports; doctor summary strict | A packet section redacted at strict; journal text stays blocked until the journal-name question (OW-W9) is answered, because the name scrubber is in an ask-first module | Open risk, not a violation |
| Audit logging on every route touching profile data | A closed vocabulary in `core/audit.py` | New actions reserved once; my approval of the journal audit vocabulary (OW-W11) | Open |
| Dual migrations | Profile chain ends at `019_export_artifacts` | A profile migration with a linear `down_revision` at the head read at merge | The plan's `012_pinboards` head is stale |
| Ask-first files untouched | All four present | Zero edits without my approval; plan 00 says none is planned | Holds today |
| No medical advice | Prohibited-pattern checks and 74 golden cases | A banned-phrase test for the new surface | Not built |
| No local model in the module | Plan: "No ML or LLM inference anywhere in the module" | No `llama_cpp` or Ollama import under the module | Not built |
| Feature flag default off | Planned `wearables_enabled = False` | Flag-off 404 proven through the real app | Not built |

Matrix of the eight integrations against the nine invariants above, built from `docs/plans/2026-10-13-wearables-00-program.md` at `d9c46952`. Nothing is built, so every cell describes the plan. Holds: the plan specifies a guard that meets the invariant. Open: the plan leaves the point to an unresolved gate or a stale reference. Conflicts: the plan records a violation; no cell reads this. Not assessable: the plan makes the integration a non-goal, so there is no design to test. Not assessed: the plan is silent.

| Integration | Plan status | Network | Isolation | Redaction | Audit | Migrations | Ask-first | Advice | Model | Flag |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Apple Health ZIP | In plan (WEAR-04 to 06) | holds | holds | holds | holds | open | holds | holds | holds | holds |
| Garmin JSON | In plan (WEAR-11a) | holds | holds | holds | holds | open | holds | holds | holds | holds |
| Garmin FIT | In plan, gated (WEAR-11b, OW-W7) | holds | holds | holds | holds | open | holds | holds | holds | holds |
| Gym log | Not in plan | not assessed | not assessed | not assessed | not assessed | not assessed | not assessed | not assessed | not assessed | not assessed |
| Body photos | Not in plan | not assessed | not assessed | not assessed | not assessed | not assessed | not assessed | not assessed | not assessed | not assessed |
| Activity tracking | Not in plan | not assessed | not assessed | not assessed | not assessed | not assessed | not assessed | not assessed | not assessed | not assessed |
| Garmin cloud API | Non-goal (§2) | not assessable | not assessable | not assessable | not assessable | not assessable | not assessable | not assessable | not assessable | not assessable |
| HealthKit | Non-goal (§2) | not assessable | not assessable | not assessable | not assessable | not assessable | not assessable | not assessable | not assessable | not assessable |

Basis in the plan for the three planned rows. Network: parsers import only the standard library (A8), with one named exception for the pinned `garmin-fit-sdk` in 11b, guarded by an AST check and a no-network test (A8, R13). Isolation: the plan's own tables live in the profile database (A2, A12), and the M2 exit criterion is that profile B cannot read profile A's rows. Redaction: the packet prints a device class from a closed map and never the source name (A7, R7), and strict redaction runs over the packet; the patient's own `GET /export/json` is the exempt full-fidelity route (D7). Free text in the symptom journal is the open risk (R12, OW-W9); it belongs to the journal (WEAR-15), not to the three imports. Audit: the vocabulary is reserved once in `core/audit.py` (A12). Migrations: the number is the profile head plus one at merge (A11, R9), the plan's head literal `012_pinboards` is stale, and the merge order is unconfirmed (OW-W13). Ask-first: the plan states that none of the files on the `CLAUDE.md` list is touched (section 7). Advice: the packet section is template-only with a banned-phrase test (R8). Model: no ML or LLM inference anywhere in the module (section 2). Flag: `wearables_enabled = False`, with a flag-off 404 (section 3). The Garmin FIT licence gate (OW-W7) is not one of the nine invariants and is discussed in E.9.7.

The migration row is a coordination problem, since other plans hard-code migration numbers and several have merged since. Wearables, Garmin, HealthKit and FIT have no code in `src` or `scripts`, and the plan is PROPOSED.

**E.9.6 Wearables plan shape.** The plan has 15 work packages, 14 risks and 6 milestones (0 to 5). Milestone 0 requires notes from an Apple export and my approval of the plan set, and no code wave starts before it. The plan's eight design questions were answered on 2026-10-14 (PR #92). Open gates OW-W0 to OW-W13 include OW-W1 (dogfood import of my own Apple export), OW-W2 (Windows performance smoke), OW-W3 (Garmin export notes), OW-W9 (journal-name risk) and OW-W11 (journal audit vocabulary). Specified safeguards are a closed device-class list in the packet instead of a filename or device name, and hostile-file guards for ZIP and XML (size caps counted on bytes read, rejection of path traversal and XML entity declarations). Apple format details are marked INFERRED and await my own export.

**E.9.7 FIT decoder measurements.** Chronology: WEAR-D5 (2026-10-14) records Garmin's `garmin-fit-sdk` "after licence read"; OW-W7 (10-22) asked for research on an MIT decoder; WEAR-FIT-LIC (10-23) records `fitdecode`; and FITDECODER-LEGAL (11-08) records "Upstream only, legal stays deferred". Garmin's FIT Protocol License (read 2026-11-26) grants internal-business use of "the FIT protocol in any software created by Licensee" and bars third-party distribution; it never mentions decoders, so independent decoders are not covered either way. `fitdecode` is MIT licensed, for its own code only, and every decoder embeds a profile generated from Garmin's SDK profile. Four decoders were measured on synthetic FIT files with network and subprocess calls patched to raise, and none triggered. One library used about 380 bytes per input byte and hit a 2 GiB cap on a 6.3 MB file, while `fitdecode` held about 17 MiB flat. The research says "no real export exists". The plan's licence gate requires "OW-W7 licence read recorded as WEAR-FIT-LIC", but WEAR-FIT-LIC records my choice of `fitdecode`, not that a `garmin-fit-sdk` pip dependency is acceptable, so the gate is not met as written; whether to accept the choice or amend the gate is mine to decide. Sources: `docs/capstone-report/fit-decoder-journey.md`; `docs/research/2026-10-22-fit-decoder/00-README.md:173`.

**E.9.8 Wilson intervals for rates quoted.**

| Rate | Interval |
| --- | --- |
| Agent co-authored commits 2,673 / 4,027 (66.4%) | 64.9% to 67.8% |
| Merged within an hour 247 / 663 (37.3%) | 33.7% to 41.0% |
| Extraction golden set 28 / 28 (in-sample) | 87.9% to 100% |
| Ten synthetic pages 129 / 140 fields (in-sample; fields cluster in 10 pages, so the true interval is wider) | 86.5% to 95.6% |
| Thirty fresh synthetic pages 366 / 420 fields | 83.6% to 90.0% |
| Donation recall, names 10 / 14 | 45.4% to 88.3% |
| Donation recall, places 6 / 8 | 40.9% to 92.9% |
| Donation recall, ages over 89, 8 / 10 | 49.0% to 94.3% |

**E.9.9 Failure catalogue and MAST.** The research note (`docs/capstone-report/research/04-papers-evals.md`, MAST entry) compares eight catalogue entries. Entries 1, 2, 3, 5 and 6 map onto MAST categories, 7 is outside its scope, and 4 and 8 have no clean home. The catalogue has 24 numbered sections; `CLAUDE.md` still says twenty-one.

**E.9.10 Local-first import sites.** Four non-test HTTP-client import sites exist: `core/external_runner.py:343` and `:376`, and `core/llm/ollama_provider.py:90` and `:109`. The Ollama provider refuses any non-local base URL, with default `http://127.0.0.1:11434`. The external runner defaults (redaction on, policy strict, break-glass off, provider empty) are in `core/config.py:152-158`; It is off by default and per-user: `api/model_settings.py:841-858` requires `consent_acknowledged`, and `core/external_runner.py:408-445` returns it only with the setting, a provider and a key set (callers `api/assistant.py:1152`, `api/interpretations.py:636`). `llama_cpp` is imported outside tests only by the provider and the dormant `model_selector.py:456`.

**E.9.11 Other.** Harness figures used in Part IV are 18 build-item runs, about 12.7 agent-hours and 10.8M tokens (`queue.md:977`; E.6.15). The repository records no dollar cost; the costs in III-B §8 are by my account.

**E.9.12 Wearables, Garmin, Apple Health and what lies beyond them (detail for Part IV §2).** The wearables plan lets a patient import a local export, see a descriptive "Wearable (patient-recorded)" trend panel, keep a symptom journal and add a redacted section to the visit-prep packet, for three metrics: resting heart rate, sleep and steps. It sits behind a default-off flag, keeps wearable rows out of the table the assistant reads, and excludes live sync, mobile apps, vendor cloud APIs and machine learning. Garmin's export has two halves: JSON the standard library reads, and binary `.FIT` files (Garmin's activity-file format) with metrics the JSON lacks. The plan first named Garmin's own decoder, whose licence restricts use and distribution; the licence texts, the decoder measurements and the chronology are in E.9.7. The MIT-licensed `fitdecode` was selected on 2026-10-23 (recorded as WEAR-FIT-LIC, Appendix C) in reply to a question an agent wrote, with an instruction to defer anything legal. Every measurement used synthetic files; no real export has been decoded. I read both licences on 2026-11-26 and still cannot judge what they permit, so no legal reading was made, only a recorded choice, and the plans still name the old decoder. The intended route decodes a local export with no network call and no vendor API. Apple Health goes through its ZIP export; HealthKit, Apple's framework for apps that read the health store on iPhone and Apple Watch, is a different matter \[65\].

Garmin's cloud API would put a vendor server in the data path, and HealthKit means an application on Apple's platforms. The plan lists both as non-goals, but no decision row mentions either. Either would need an explicit decision weighing convenience against the local-first guarantee, which I would disclose. I have not made that decision.

Gym, body-part and activity tracking have no plan, so I can only say what a design would have to satisfy. A hand-entered gym log is free text about me in the per-profile database, so it would need a profile migration, audit logging and redaction before export. Body-part photographs would enter the lab-report image path: image uploads are typed `lab_image` and read by the same extractor (`modules/ingest.py:156-157`). Model commentary on training would meet the no-medical-advice invariant, whose prohibited patterns cover diagnosis and dosing and not exercise prescription, so I would have to decide whether training advice falls inside it.

**E.9.13 The opt-in donation pipeline (detail for Part IV §2).** The pipeline is built and held. Its code and tests are on `origin/main`. Collection is blocked because the detector missed uncued identifiers at recall below the 95% bar selected on 2026-10-19 in answer to an agent-written question (recorded as DON-RECALL, Appendix C). Recall was 10 of 14 for names, 6 of 8 for places and 8 of 10 for ages over 89 (recorded as DON-RECALL-R2, 2026-10-20), and three on-device name-recognition detectors measured afterwards also fell short. The repository says donation stays off until a measured recall bar is met. There is no global donation flag. Consent is per purpose and per profile, and with no consent row the API reports `granted = false` (`api/donation.py:69-73`), so donation is off until I grant consent.

### E.10 Re-checks of 2026-11-26

I re-ran the full test runs and the hedged claims a machine could settle, at `d9c46952` (Asclexis) and `1c77bc8a` (SmartMatch), on synthetic data and a shared 4-vCPU Linux host (Python 3.13.18; 3.11.18 where noted). What needs my machines or real models is in Appendix H.

**E.10.1 Asclexis, full runs.**

| Check | Outcome |
| --- | --- |
| Backend collection | 5,350 (Python 3.11.18 and 3.13.18, no `sentence-transformers`); 5,352 with it; 236 above the 5,114 baseline |
| Backend suite, 3.13.18, no optional packages | 16 failed, 5,331 passed, 4 skipped in 496 s; 13 failed with a clean PATH (three had `rm` missing). `CLAUDE.md`'s five environmental failures are among them |
| Same, outbound sockets blocked | 5,327 passed, 20 failed; the 8 logged connections were all to 127.0.0.1 |
| 3.11.18 against 3.13.18 | Same failures; pipeline subset 869 passed, 1 failed, 1 skipped on both; extraction output identical |
| Frontend | `tsc` clean; Vitest 1,451 passed in 88 files |
| Playwright | 847 listed (845 `chromium`). `chromium` in Chrome 158: 833 passed, 9 failed, 3 skipped in 28.8 min; on an idle rerun one failure passed and 8 stillness-gate tests in `ui-gates.spec.ts` kept failing, cause not found. `real-pdf-local` 2 of 2 |
| Eval gates | Agent gate 74 cases pass; legacy gate 8 cases pass |
| RSI replay | `plugin validate` and `plugin test` exit 0 (66 pass); fixture `gate ok (49)` (CLI 2.1.332; CI pins 2.1.305) |
| Security gate | Bandit 0 high, 10 medium, 28 low; `pip-audit` clean; gate passes |

**E.10.2 SmartMatch, its own checks.**

| Check | Outcome |
| --- | --- |
| Collected tests | 12,474 (README's 1,817 is stale) |
| No-database lane | 8,877 passed, 20 skipped, 3 xfailed; CI gate 8,899 passed, 2 skipped |
| Integration lane, PostgreSQL 16.15 | 3,514 passed, 1 failed, 22 skipped. The failure is a test frozen to 2026-11-02 against a real-clock constraint; I did not edit it. The skipped file passes 30 of 30 on a scratch database |
| `make check` | Exit 0, all nine gates |
| Frontend | Typecheck and build pass; 1,269 component and 205 node tests pass |
| Matching accuracy | None measured; 97 golden cases pin scoring behaviour |
| Load tests | Scripts exist; no results are committed beyond one archived loopback baseline; I ran none |
| Deployment | Documents describe one GCE VM running the docker-compose appliance behind a Cloudflare Tunnel, nothing on managed cloud; I did not check the live host |

**E.10.3 Fresh-seed measurements** (synthetic: 30 new pages, seeds 2000 to 4000, 420 analytes).

| Measurement | Result |
| --- | --- |
| OCR product path, fresh pages | 366 of 420 (87.1%; Wilson 83.6 to 90.0%), against 129 of 140 on the original ten; 5 found values wrong with no warning (Chloride 98 stored as 86) |
| Ruled-line removal off | 323 of 420 fresh; 116 of 140 original |
| Tesseract fallback | 238 of 420 (56.7%; 51.9 to 61.3%) |
| Document classifier | 42 of 57 (73.7%; 61.0 to 83.4%); 21 repository documents and 36 I wrote |
| Advice classifier, 30 fresh questions | 5 caught, 25 missed |
| Injection patterns, 20 fresh phrasings | 0 caught |

**E.10.4 Defects found.** I changed no repository file.

| Finding | Evidence |
| --- | --- |
| Strict redaction leaves an MRN after "MRN:" | `Jane Doe MRN: A1234567` keeps the identifier; `redaction.py` is ask-first |
| `/export/questions` returns identifiers verbatim | Quotes with an SSN, MRN or phone number come back; outside the D3 exemption |
| The FHIR bundle fails the R4 schema | 3 errors in 10 resources: `DocumentReference` lacks `content`; `Encounter.class` has a forbidden `text` |
| Advice classifier and injection patterns miss fresh phrasings | 25 of 30 and 20 of 20 missed |
| A lower bound is stored as `ref_low` | LDL `(<100)` on `lab_04` stored as `ref_low=100.0` |

### E.11 Practitioner survey: full counts

Five anonymous responses, all with the consent box ticked. By my account, the survey's ethics review was approved. Counts are out of 5, and an answer nobody chose is left out. Questions marked "ticks" allowed several answers. Q7 asked for one answer but collected several, so I count ticks. Q10a to Q10c are single-item measures. The sample is a convenience sample from my network and every answer is self-report.

| Question | Answers (count of 5) |
| --- | --- |
| Q1 Years of experience | 1 to 3: 3; 4 to 7: 1; 8 to 15: 1 |
| Q2 Organization size | Large (over 1,000 people): 4; small (under 50 people): 1 |
| Q3 How often an agent is used | Many times every day: 5 |
| Q4 Tools used in the last 3 months (ticks) | Terminal or command-line coding agent: 5; agent inside an IDE: 4; hosted or cloud background agent: 3; chat assistant: 2; in-house or self-hosted agent: 2 |
| Q5 Share of changes substantially written by an agent | Over 75%: 5 |
| Q6 Pull request volume against 12 months ago | Many more: 5 |
| Q7 Step taking the most time (ticks) | Testing and checking it works: 5; specifying or planning: 3; reviewing agent-written code: 2; waiting for or steering the agent: 1 |
| Q8 Review capacity has kept up with change volume | Disagree: 3; neither agree nor disagree: 1; agree: 1 |
| Q9 Expected output per developer | Raised a lot: 3; raised slightly: 1; not changed: 1 |
| Q10a "I read every line of agent-written code before it is merged" | Strongly disagree: 2; disagree: 2; agree: 1 |
| Q10b "I rely mainly on tests, linters or type checks rather than reading the diff" | Agree: 3; strongly agree: 2 |
| Q10c "I have merged an agent-written change that I later found was wrong" | Agree: 3; neither agree nor disagree: 1; disagree: 1 |
| Q11 Verification practices (ticks) | Run the existing test suite: 4; second agent or model review: 4; run it by hand: 4; ask the agent to write tests first: 2; read the full diff: 1; human teammate review: 1; spot-check only: 1 |
| Q12 Guardrails (ticks) | Reusable skills, playbooks or prompt templates: 4; subagents or multi-agent workflows: 3; written instruction files: 2; pre-commit or CI checks: 2; hooks or scripts that run automatically: 2; limits on data or repositories: 1; limits or sandboxing on commands and files: 1 |
| Q13 Adoption speed against the industry | About the same: 3; somewhat slower: 1; no answer: 1 |
| Free text: reasons for the adoption pace (3 answers, paraphrased) | Proprietary hardware work that agents cannot be given data for, with limited capacity for locally hosted models; a large company that adapts slowly; models vetted for safety and security before employees may use them |
| Free text: one change in how they work (4 answers, paraphrased) | Two describe doing more work in less time; one no longer writes code by hand and instead plans, designs and aligns with the agent, then tests what it built; one uses agentic coding as much as possible |

## Appendix F. Reproducing every number

### F.1 How to re-run

In commands, `D` is the decisions file (path in the introduction); set it first. Plan documents under `docs/plans/` whose names end in `-plan` are written without the `.md` extension.

Commands name commit `d9c46952`, so any full clone gives the same answer, and file reads use `git ls-tree`, `git show` and `git grep`, so no checkout is needed. Four need more: R13 and R14 need the GitHub CLI authenticated for the repository (`{owner}/{repo}` comes from the clone's remote); R28 needs the tree extracted (`git archive d9c46952 | tar -x -C <empty directory>`) and Python 3.11 with the backend requirements; R33 runs in a clone of the SmartMatch repository. The collected-test figure depends on installed packages: 5,350 without the optional `sentence-transformers` and 5,352 with it (both counted on 2026-11-26). F.15 has the 2026-11-26 commands. Scripts that exist only as untracked local files are not cited as commands, except in F.15, which marks them as scratch files.

### F.2 The numbers

| # | Number | Value at `d9c46952` | Command |
| --- | --- | --- | --- |
| R1 | Commits reachable | 4,027 | `git rev-list --count d9c46952` |
| R2 | Non-merge commits | 2,982 | `git rev-list --count --no-merges d9c46952` |
| R3 | Merge commits | 1,045 | `git rev-list --count --merges d9c46952` |
| R4 | Root commit | 1; `5b185e99`, 2025-12-28 | `git rev-list --max-parents=0 d9c46952`; `git log -1 --format='%h %ad' --date=short 5b185e99` |
| R5 | Commits per author month | see B.2 | `git log d9c46952 --format=%ad --date=format:%Y-%m \| sort \| uniq -c` |
| R6 | Merge commits per author month | see B.2 | same, with `--merges` |
| R7 | Commits with `Co-Authored-By: Claude` | 2,673 | `git log d9c46952 -i --grep='Co-Authored-By: Claude' --format=%h \| wc -l` |
| R8 | Those commits per author month | see B.2; sums to R7 | `git log d9c46952 -i --grep='Co-Authored-By: Claude' --format=%ad --date=format:%Y-%m \| sort \| uniq -c` |
| R9 | Commits with a `Claude-Session` trailer | 267 | `git log d9c46952 -i --grep='Claude-Session' --format=%h \| wc -l` |
| R10 | Co-author trailers by model | Opus 5.5 1,389; Sonnet 5.5 754; Haiku 5.5 279; Fable 5 107; Opus 5 77; "Claude" 19; Opus 4.5 15; Sonnet 5 10; Cursor 9; Haiku 4.5 9; Opus 4.8 8; Opus 4.6 4; Devin 3; Sonnet 4.6 2 | `git log d9c46952 -i --grep='Co-Authored-By:' --format='%(trailers:key=Co-Authored-By,valueonly)' \| sed 's/<.*//;s/ *$//' \| grep -v '^$' \| sort \| uniq -c \| sort -rn` |
| R11 | Distinct commit dates; busiest day | 116; 224 on 2026-10-20 | `git log d9c46952 --format=%ad --date=short \| sort -u \| wc -l`; `... \| sort \| uniq -c \| sort -rn \| head -5` |
| R12 | Commits in October 2026 | 2,390 by author month (R5); 2,385 by committer date with the range pinned to 00:00 UTC | `TZ=UTC git log d9c46952 --since='2026-10-01 00:00:00' --until='2026-11-01 00:00:00' --format=%h \| wc -l` |
| R13 | Merged pull requests | 663 | `gh api --paginate 'repos/{owner}/{repo}/pulls?state=closed&per_page=100' --jq '.[] \| select(.merged_at != null) \| .merged_at[:7]' \| sort \| uniq -c`, then add the counts |
| R14 | Merged pull requests by month | 02: 3; 06: 3; 07: 8; 09: 7; 10: 393; 11: 249 | the R13 command; the left column is the month |
| R15 | "Merge pull request" subjects | 655 | `git log d9c46952 --format=%s \| grep -c '^Merge pull request'` |
| R16 | Merges that are not pull requests | 390, of which 145 are "Merge remote-tracking branch 'origin/main'" | `git log d9c46952 --merges --format=%s \| grep -vc '^Merge pull request'`; `git log d9c46952 --format=%s \| grep -c "^Merge remote-tracking branch 'origin/main'"` |
| R17 | Skills | 36 (32 process, 4 project-domain) | `git ls-tree -r --name-only d9c46952 \| grep -c '^.claude/skills/.*SKILL.md$'`; same with `^skills/` |
| R18 | Failure modes in the catalogue | 24 | `git show d9c46952:docs/agentic/recurring-failures.md \| grep -c '^## [0-9]'` |
| R19 | Migrations | 3 master + 19 profile = 22 | `git ls-tree -r --name-only d9c46952 \| grep -cE '^src/backend/migrations/(master\|profile)/versions/.*\.py$'` |
| R20 | Golden agent cases | 74 | `git ls-tree --name-only d9c46952:src/backend/tests/agent/golden \| wc -l` |
| R21 | Backend modules | 45 top-level; 78 recursive | `git ls-tree --name-only d9c46952:src/backend/modules/ \| grep -c '\.py$'`; `git ls-tree -r --name-only d9c46952 src/backend/modules \| grep -c '\.py$'` |
| R22 | Jobs in `ci.yml` | 12 | `git show d9c46952:.github/workflows/ci.yml \| awk '/^jobs:/{j=1;next} j&&/^  [a-z0-9-]+:$/' \| wc -l` |
| R23 | Jobs in the other two workflows | 1 each (`nightly-gates`, `npm-audit`) | same awk on each file |
| R24 | Project subagents | 5 | `git ls-tree --name-only d9c46952:.claude/agents \| wc -l` |
| R25 | MCP servers in `.mcp.json` | 1 (`serena`) | `git show d9c46952:.mcp.json \| python3 -I -c "import json,sys;print(list(json.load(sys.stdin)['mcpServers']))"` |
| R26 | Hook events in `.claude/settings.json` | PostToolUse, PostToolUseFailure, SessionEnd | same, with `['hooks'].keys()` on `.claude/settings.json` |
| R27 | Claims-ledger rows (C and H) | 53 | `git show d9c46952:docs/capstone-report/claims-ledger.md \| grep -c '^\| [CH][0-9]'` |
| R28 | Backend tests collected | 5,350 (10.73 s, 0 collection errors); 5,352 with `sentence-transformers` | in the extracted tree: `cd src/backend && python -m pytest tests/ -p no:cacheprovider -q --collect-only \| tail -1` |
| R29 | Test function definitions | 2,847 in `.py` files; 2,896 in all files under the tests directory (241 files) | `git grep -hE '^\s*(async )?def test_' d9c46952 -- 'src/backend/tests/*.py' \| wc -l`; same with `-- src/backend/tests` |
| R30 | Decision rows | 613 data rows; 613 distinct first cells | `git show d9c46952:$D \| sed -n '11,623p' \| wc -l`; `... \| awk -F'\|' '{print $2}' \| sort -u \| wc -l` |
| R31 | Followed / chose another / no mark | 444 / 39 / 130 | `git show d9c46952:$D \| sed -n '11,623p' \| awk -F'\|' '{v=tolower($(NF-1)); gsub(/\*/,"",v); gsub(/^ +\| +$/,"",v); if (v ~ /^yes/) y++; else if (v ~ /^no/ && v !~ /no option\|no recommendation\|no recommended/) n++; else o++} END{print y, n, o}'` |
| R32 | Rows by first ISO date month | 2026-10: 406; 2026-11: 162; 2026-09: 24; 2026-07: 1; 2025-08: 1; none: 19 | `... \| sed -n '11,623p' \| awk '{ if (match($0,/20[0-9][0-9]-[0-9][0-9]/)) m[substr($0,RSTART,7)]++; else m["none"]++ } END{for(k in m) print k, m[k]}'` |
| R33 | SmartMatch commits | 2,304, 2026-08-17 to 2026-10-29; 167 / 1,641 / 496 by month | in the SmartMatch clone: `git rev-list --count 1c77bc8a`; `git log 1c77bc8a --format=%ad --date=format:%Y-%m \| sort \| uniq -c` |

### F.3 Dated series

Earlier values for several quantities are in `report-draft.md@d9c46952:L723-L757`; the last column is the present reference state. Differences between rows reflect the history growing, except where stated.

| Quantity | 2026-11-11 (`e5c7bf80`) | 2026-11-17 (`e979fb36`) | 2026-11-24 (`d9c46952`) |
| --- | --- | --- | --- |
| Commits reachable | 3,836 | 4,017 | 4,027 |
| Merged pull requests | 593 (taken with `gh pr list`) | 660 | 663 |
| Commits with a Claude trailer | 2,563 | 2,667 | 2,673 |
| Opus 5.5 trailers | 1,323 | 1,383 | 1,389 |
| Backend tests collected | 4,984 | 5,352 | 5,350 |
| Failure modes in the catalogue | 21 | 24 | 24 |
| Jobs in `ci.yml` | 11 | 12 | 12 |
| October commits (unpinned `--since`) | 2,371 | 2,401 | 2,387 |

### F.4 Method notes that change numbers

- **Merged pull requests.** The REST list and the search total both give 663 (re-read). `gh pr list` (GraphQL) returned HTTP 403 when I first tried it. Later merges raise the count.
- **October counts.** `git log --since/--until` filters on committer date in the machine's time zone, and a date without a time means the current clock time. On one commit, ranges pinned to 00:00, 08:00, 16:00 and 23:59:59 UTC give 2,385, 2,395, 2,422 and 2,379 commits (1,584, 1,588, 1,609 and 1,573 with a trailer), which covers every earlier unpinned value (last row of F.3). Quote only a month histogram with `--date=format:%Y-%m` (author date; 2,390 and 1,584) or a `--since` pinned with `TZ=UTC` and a time of day.
- **Authorship.** Author names appear in several spellings (my aliases and one agent identity); no count is split by author beyond B.1's groups.
- **Trailer definitions.** 2,673 commits carry a Claude trailer (66.4% of 4,027). 2,685 carry any co-author trailer, adding 9 Cursor-only and 3 Devin-only commits; only the model table of Part III-A uses that count. The era table of Part 0 gives 2,388 Claude-trailer commits in October and November; the any-trailer rule gives 2,399.
- **Test counts.** Four test numbers appear in the report, each right for its own definition. Collected by pytest: 5,350, or 5,352 with `sentence-transformers` (R28). `def test_` lines in all files under the tests directory: 2,896 in 241 files (R29, the headline static count); in `.py` files only 2,847, the 49-line difference being the test-data fixture `src/backend/tests/fixtures/weaken/weaken_cases.txt` (an unanchored `git grep -c 'def test_'` gives 2,899). The baseline in `CLAUDE.md:30` is 5,114, so my collected count is +236 against it; the baseline lags by design (`CLAUDE.md:30-42`: the main session updates it in a batch after merging, SLOT-RULE-2), and the "plus or minus 2" for optional packages cannot explain 236. A backend-only archive collects 5,215 tests with 14 errors (E.7.1). A complete backend run (E.7.2) reported 24 failed, 5,323 passed and 4 skipped, which sums to 5,351. The extra outcome is the module-level skip of `tests/test_embedding_no_network.py` when `sentence-transformers` is absent: pytest reports one skipped result that `--collect-only` does not count (junit checked). With the package installed, the outcomes and the collected count are both 5,352.
- **Counts of merges.** Commits with two or more parents: 1,045 (R3). Of those, subjects beginning "Merge pull request": 655 (R15). Other merges: 390 (R16), including 145 branch syncs that do not change `main`. Pull requests GitHub marks as merged: 663 (R13), the number I use. The history alone gives 658: the 655 subjects plus three squash-style subjects ending "(#N)". The REST list has 8 more than the subject list: #3, #10, #11, #15, #16, #273, #306 and #311. #306 and #311 are squash merges. I have not traced how the other six landed (F.15), and git cannot count pull requests that landed without a merge commit. Since 2026-10-01 the history gives 639 merge commits against GitHub's 642. By month, the 655 subjects fall as 2, 4, 3, 7, 394 and 245 from February to November, against the REST months 3, 3, 8, 7, 393 and 249 in R14: the same history cut by a different date.
- **CI samples.** The live CI figures cover 200 runs, 3 of which stalled (E.6.10). A second window of 200 push runs on `main` is in E.7.10; the two populations and dates differ.
- **Machine figures.** Hardware figures are doc-reported: a Ryzen 9 5900X (12 cores, 24 threads), an RTX 3080 with 10 GiB and 37 GiB of RAM visible through WSL2 (`qwen3-4b-tier.md:62`; 2026-11-11 in `pyslot.sh:4`). Earlier notes say 22 GiB with 6 vCPU (2026-10-20) and 12 GB (2026-10-01). I read these as one laptop under different WSL memory caps but have not confirmed it (Appendix H).

### F.5 What I did not re-measure

On 2026-11-26 I re-ran the repository's own checks and SmartMatch's (F.15). Not re-measured: the stillness and timing gates on a quiet machine; a second rating of the decision-row themes; claims-ledger rows not cited in Appendix D; `docs/research` beyond the quoted lines; model-quality, speed and memory figures marked doc-reported; Codex review results; the Windows machine; and the build-program workflows. Every accuracy figure in this report comes from synthetic data. I used my own lab reports locally in development and testing but have not scored extraction on them (Appendix H).

### F.6 Part 0: commands and claim to source

Run from a clone with `origin/main` at `d9c46952`; `R=origin/main`.

```
git rev-list --count $R                                    # 4027
git log $R --format=%ad --date=format:%Y-%m | sort | uniq -c   # monthly counts
git log $R --format=%an | sort | uniq -c | sort -rn        # author names
# co-author trailers (total 2673)
git log $R --format='%H%x01%b%x02' | tr '\n' ' ' | tr '\002' '\n' | grep -ci 'Co-Authored-By: Claude'
# era counts (author dates): 2 24 61 11 43 213 65 3608
git log $R --format=%ad --date=format:%F | awk '{d=$1;e=(d<"2026-01-07")?0:(d<"2026-02-07")?1:(d<"2026-04-01")?2:(d<"2026-06-01")?3:(d<"2026-07-01")?4:(d<"2026-09-01")?5:(d<"2026-10-01")?6:7;c[e]++}END{for(i=0;i<8;i++)printf "%d ",c[i]}'
# hook registry: three entries, all session_log.py
git show $R:.claude/settings.json
# earliest PreToolUse / AgentShield in all history (865c87c3, 2026-09-09)
git log --all --reverse -S'PreToolUse' --format='%h %ad' --date=short -- . ':!*.pdf' | head -1
git log $R --reverse -S'AgentShield' --format='%h %ad' --date=short -- . ':!*.pdf' ':!*.docx' | head -1
git grep -il agentshield $R -- . ':!*.pdf' ':!*.docx' | wc -l    # 16
# .gitignore history and first .claude file
git log $R -S'.claude/' --format='%h %ad %s' --date=short -- .gitignore
git log $R --diff-filter=A --format='%h %ad' --date=short -- .claude | tail -1    # 9169c3ee 2026-07-01
# static test size
git grep -c 'def test_' f147ed21 -- src/backend/tests | awk -F: '{s+=$NF;n++}END{print s,n}'   # 446 44
git grep -c 'def test_' $R -- src/backend/tests | awk -F: '{s+=$NF;n++}END{print s,n}'         # about 2,899 / 241
# May PDFs against committed blobs; May commit size
sha256sum <local copy>.pdf; git show $R:CS4610_Report_Demo/HealthCentral_CS4610_Final_Report.pdf | sha256sum
git show --stat f147ed21 | tail -1                                      # 67 files, 3407 insertions
# "Opus 4.7" and reranker
git grep -l 'Opus 4.7' $R | wc -l; git log $R -i --grep='Opus 4.7' --format=%h | wc -l    # 0, 0
git grep -ci rerank $R -- src/backend/modules/rag.py                    # no output = 0
# MCP configuration
git show $R:.mcp.json
```

Counting rules: name counts are `git grep -il` over the tree excluding PDF and DOCX; first traces use `git log --reverse -S` with the same exclusions.

| Claim | Source |
| --- | --- |
| 4,027 commits, 2025-12-28 to 2026-11-22; first commit changes only `.gitattributes`; import is 70 files, 14,397 lines | `git rev-list`; `git show --stat 7253319b` |
| May PDFs match committed blobs; committed in `f147ed21` (2026-05-15; 67 files, 3,407 insertions) | SHA-256 prefixes `009bf9e352c0c492` (Implemented Report), `8509bd9b65848440` (Companion); `git show --stat f147ed21` |
| Monthly and era counts; trailer counts per era; 364 authored as "Claude" | commands above |
| Product at `f147ed21`: SQLite default, localhost host, external runner with OpenAI and Anthropic providers, strict redaction default, no desktop shell, no `CLAUDE.md`, `.claude/` or `.mcp.json` | `git show f147ed21:<path>`; `config.py:35-44` |
| Document encryption AES-GCM, 32-byte key required, per-profile key | `src/backend/core/security.py:443-466`; `core/document_crypto.py:19-36` |
| Master database plain SQLite | `CS4610_Report_Demo/README.md@d9c46952` |
| Hook configuration: three entries, all the session logger | `.claude/settings.json` (`de5b7009`) |
| `.claude/` ignored 2026-02-12; no `.claude` file committed before 2026-07-01 | `5de0a3b6`; `9169c3ee` |
| User-level inspection (33 agent files, 17 named for GSD, PreToolUse hooks for GSD and a continuous-learning tool only, AgentShield pack cached but unregistered) | `audit/2026-09-25/plans/03-phantom-layer.md` (cited; it describes my own `~/.claude`, so I cannot re-run it here, Appendix H); `docs/capstone-report/claims-ledger.md:67-68` for status |
| Gap recorded 2026-09-09; correction `7b2ff1fc`; merge `f9f8f69b` | `docs/research/2026-09-08/10-demonstration-artifact.md:349-350,452` |
| GSD artifacts and milestones | `c074d624`, `77ef0a55`, `fef9001b`, `f986291e` |
| Rename: decision, screening, sequence, kept identifiers, readings | `docs/archive/plans/2026-07-07-rename-audit-and-shortlist.md:5`; `docs/superpowers/specs/2026-07-30-remediation-and-asclexis-design.md:101-103`; `docs/brand/brand-guidelines.md:15-22` |
| Date-parser root cause and fix | `9a560f04` body; the June 11 breakage map, row 1 |
| Skills 36 (32 + 4); five agent files; failure-mode count 24 | R17, R24, R18 |

### F.7 Part I: environment, commands and claim to source

Environment: a Python 3.11 virtual environment from the backend requirements minus `llama-cpp-python`, `sentence-transformers` and `weasyprint`; the commit extracted with `git archive origin/main` into a clean directory (no `.git`), run from `src/backend`.

| Quantity | Command | Result |
| --- | --- | --- |
| Commits, first, head | `git rev-list --count origin/main`; `git log origin/main --reverse --format='%h %ad %s' --date=short \| head -1`; `git log origin/main -1 ...` | 4,027; `5b185e99` 2025-12-28; `d9c46952` 2026-11-22 |
| Routers | `grep -c include_router src/backend/api/__init__.py` | 19 |
| Route handlers audited | AST scan of `@router.<verb>` functions in `src/backend/api/*.py`; audit helper referenced directly or one same-file helper down | 137 handlers; 126 audited; 11 not |
| Modules, pages | `ls src/backend/modules/*.py \| wc -l`; `find src/backend/modules -name '*.py' \| wc -l`; `ls src/frontend/src/pages/*.tsx \| wc -l` | 45; 78; 17 |
| Migrations | `ls src/backend/migrations/{master,profile}/versions/` | 3; 19 |
| Frontend stack | `src/frontend/package.json` | React 18.3.1, Vite ^7.3.0, Tailwind ^4.3.3, TanStack Query ^5.17.0, React Router ^7.18.4, Vitest ^4.0.16, Playwright ^1.58.1, TypeScript ^5.3.3 |
| Feature ledger | parse `feature_list.json` | 27 entries: 19 completed, 7 pending, 1 in progress |
| Matrix statuses | script over the status column of `specs-compliance-matrix.md` | table in E.2.12 |
| Failure-mode sections | `grep -c '^## ' docs/agentic/recurring-failures.md` | 24 |
| Collected tests | `python -I -m pytest tests/ --collect-only -q -p no:cacheprovider` | 5,350, 0 errors |
| Agent gate | `python -I scripts/agent_eval_gate.py` | PASS, exit 0 |
| Targeted tests | `python -I -m pytest tests/test_extraction_golden.py tests/test_redaction.py tests/test_backup_routes.py -q -p no:cacheprovider` | 261 passed in 17.05 s |
| Agent package model calls | `grep -rE 'ModelRunner\|get_model_runner\|llama_cpp\|ollama\|httpx\|openai\|anthropic\|\.generate\(' modules/agent` | one hit, a docstring at `guardrails/redaction_gate.py:16` |
| First vault commit | `git log origin/main --reverse -S'ProfileDbSession' --format='%h %ad %s' --date=short \| head -1` | `562b151e` 2026-01-07 |
| Scheduler start | `git log origin/main --reverse -S'await start_notification_scheduler()' -- src/backend/main.py` | `124bd292` 2026-10-01 |
| `dev.ps1` | `git log origin/main --format='%h' -- dev.ps1 \| wc -l`; `git grep -c "" origin/main -- dev.ps1` | 31 commits; 1,374 lines |
| Backup commits | `git log origin/main -i --grep=backup --format=%h \| wc -l` | 76 |
| Testers | `git grep -n -i tester origin/main` | one hit, `audit/2026-09-25/waves/scaffold/GAMIFICATION-V2.md:39`, a hypothetical (no repository record of the testers) |
| Playwright listing | `npx playwright test --list --project chromium` (Playwright 1.58.1, from the commit's lockfile) | 845 tests in 38 files; 847 in 39 for all projects; run on 2026-11-26 (F.15) |

The matrix header says 1,381 tests and its GATE-02 row says 1,370 (both October). The `0.7` that the repository's rules forbid lowering is an assertion in a test (`tests/test_rag_pipeline.py:269`) and is not a production cutoff. A full backend run is in E.7.2.

| Claim | Source |
| --- | --- |
| `127.0.0.1` bind; CORS list; `/api/v1` prefix | `src/backend/main.py:191,128,174` |
| Master database plain SQLite; flag guards SQLCipher presence | `core/config.py:41,44`; `core/database.py:86-110` (no `PRAGMA key`) |
| Vault engine, key pragma, migrations on open | `core/profile_database.py:317-410` |
| PBKDF2 600,000; AES-GCM; Fernet; DPAPI with fallback | `core/security.py:190-195,314-345,466` |
| `ProfileDbSession` answers 401; docstring says 403 | `core/auth.py:300-341` |
| Profile id from the token subject | `core/auth.py:191` (matrix row ISO-03; re-read on 2026-11-26) |
| Windows sqlcipher3 wheel, hash pin, refusing launcher | `63b3bc71`, `6d963cad`; `dev.ps1:542,594,601-626,735-742` |
| Import cap 50 MB | `core/config.py:133`; `modules/ingest.py:110-112` |
| Extraction routing; OCR opt-in; telemetry off | `modules/extract.py:98-134,398,897,992`; migration `018_ocr_opt_in`; `ceeaf538` |
| Observations created unverified | `api/documents.py:723,836` |
| Verify and unverify routes | `api/observations.py:458,666` |
| Extraction card 28/0/0 (2026-10-18) and 26/0/2 (2026-10-17) | `docs/agentic/eval-cards/extraction.md`; test HC-EXTR-003 |
| Agent default on; five tool calls; no model call | `modules/agent/settings.py:19`; `state.py:19`; `37655659` |
| Legacy path abstains on failed validation | `api/assistant.py:268-282,1258` |
| Trust score computed, not constant | `api/assistant.py:1025-1040`; `cc202d98`; PR #21 |
| 11 prohibited patterns | `modules/interpret_safety.py:49-68` |
| Three redaction levels | `modules/redaction.py:241` |
| Doctor summary redacted before storing | `api/export.py:685`; `modules/export.py:248` |
| Break-glass UI warning exists | `ExplainAssistant.tsx:506`; `ResultsPage.tsx:443`; `settings/AdvancedSection.tsx:621`; tests HC-EXT-003 and HC-EXT-005 (read, not rendered) |
| Audit choke point and allow-lists | `core/audit.py:36,90,119-172,174,202` |
| Profile reads audited | `e01de172` (2026-11-06); `api/profiles.py:345,556,662,1173` |
| Backup history | `api/backup.py:375-380`; `recurring-failures.md` section 1; B.7 |
| Scheduler start | `124bd292`; `main.py:82-83` |
| Backup tests that had passed: 32; new `tests/test_backup_routes.py` has 8 tests | `docs/agentic/recurring-failures.md`, section 1 |
| Garmin local FIT route | `docs/capstone-report/fit-decoder-journey.md` |

### F.8 Part II-A: environment, commands and claim to source

Environment: Python 3.13 with a subset of the backend requirements (RapidOCR 3.10.0, onnxruntime 1.31.0, pdfplumber 0.11.11, pypdfium2 5.15.2, SQLAlchemy 2.0.58, Alembic 1.20.1, FastAPI 0.165.0, pytest 9.2.0); `llama-cpp-python`, `sentence-transformers` and Playwright not installed. I re-ran this section on Python 3.11.18 on 2026-11-26 with identical results. Git commands ran standalone against a full clone.

| Number | Command or procedure |
| --- | --- |
| `extract.py` commits by month | `git log origin/main --format=%ad --date=format:%Y-%m -- src/backend/modules/extract.py \| sort \| uniq -c` |
| Defect lines | `git show origin/main:src/backend/modules/extract.py \| sed -n '706p;853,856p;886,891p'` |
| CSV converter | `git show origin/main:src/backend/modules/import_structured.py \| sed -n '67,70p'` |
| Date rules | `git show origin/main:src/backend/api/documents.py \| sed -n '728,731p;882,884p;988,996p'` |
| FHIR filter | `git show origin/main:src/backend/modules/fhir_export.py \| sed -n '357,378p'` |
| Trends has no verified filter | `git show origin/main:src/backend/api/observations.py \| sed -n '729,760p' \| grep user_verified` (no match) |
| Golden manifest counts, thresholds | `git show origin/main:src/backend/tests/fixtures/extraction_golden/manifest.json`; `git show origin/main:src/backend/tests/test_extraction_golden.py \| sed -n '5,13p;34,41p'` |
| Migration 018 body | `git show origin/main:src/backend/migrations/profile/versions/018_ocr_opt_in.py \| sed -n '30,41p'` |
| Revision counts | `git ls-tree --name-only origin/main src/backend/migrations/profile/versions/ \| grep -c '\.py$'`; head and linearity from Alembic `ScriptDirectory` on both chains (19 profile, head `019_export_artifacts`; 3 master, head `003_kb_canonical_names`) |
| No skill mentions analytes | `git grep -il analyte origin/main -- '*SKILL.md'` (no output) |
| No `leukocyte count` synonym | `git log -S"leukocyte count" origin/main -- src/backend` (no output) |
| No "not understood" message | `git grep -niE 'not understood' origin/main -- src` (no output) |
| Golden scorer | Run the scorer in `tests/test_extraction_golden.py` on the manifest; 5 tests pass in under a second |
| OCR ten-page set | Generate ten pages to the research note's specification (four ruled grids, three columns, three summaries, 14 analytes each, seeded; blur 0.6 to 1.0, rotation 0.2 to 0.4 degrees, JPEG quality 50 to 75), run `ExtractModule.extract_from_image` with `OCR_ENABLED=true`, and compare to ground truth by analyte, value and unit. Output: found 129, value-correct 128, unit-correct 129, spurious 0, of 140 |
| Parser behaviours (bounds, comma, BOM, dates, classifier, normalizer) | Call the named functions on the quoted inputs; each is a one-line call |

I reproduced the ten-page OCR result on 2026-11-26 (129 of 140 found, 128 values and 129 units correct, 0 spurious). It takes two uncommitted scripts in order (F.15).

| Claim | Source |
| --- | --- |
| Upload validation, 50 MB, extensions, typing rules | `modules/ingest.py:93-114,131-173`; `core/config.py:133`; `config/.env.example`; `modules/extract.py:377-396` |
| SHA-256, AES-GCM with per-document IV and bound document id | `modules/ingest.py:116-129,186-193`; `core/security.py:443-479`; claims-ledger row C21 |
| OCR gating, pages without text | `api/documents.py:641-661,676-681`; `modules/extract.py:127,428-457`; `DocumentInbox.tsx:44,475-477` |
| Structured import branch, no chunks | `api/documents.py:536,741,780-903,1250-1256`; `15b152cb` |
| CSV decimal comma 52.0; BOM zero rows | `modules/import_structured.py:69,121-190`; `api/documents.py:885,895` |
| FHIR importer `code.text` only | `modules/import_structured.py:242-308` |
| OCR decision rows | decisions file:395,414,434,493,530,537 |
| RapidOCR models, hashes, no download | `modules/extract.py:118-125,152-195` |
| Ruled-line removal; no spacing repair | `modules/extract.py:203-218,251`; `docs/research/2026-10-22-rapidocr/00-README.md` |
| OCR opt-in default, launcher, probe | `core/config.py:135,233,330-334`; `dev.ps1:745-769`; `models/model_settings.py:115-119`; `b58bbd4b` |
| Migration 018 body, cost, downgrade | `018_ocr_opt_in.py:12-14,35,38-40`; `006_ocr_preference.py:27`; `c9404be4`; `tests/test_fk_migration_017.py:2509` |
| Research and re-run numbers 117, 116, 49/56, 38/56 | `docs/research/2026-10-22-rapidocr/00-README.md`; E.3.5 |
| Confidence cap 0.7, review threshold 0.8 | `modules/extract.py:511,958,1060`; `api/documents.py:979-997` |
| OCR text feeds retrieval chunks | `api/documents.py:741`; `f147ed21` |
| One-sided bound defect | `modules/extract.py:709-735,855,888-890`; why tests missed it: `tests/test_extraction_pipeline.py:238,246-248` |
| Golden set: 8 documents, 28 rows, `synthetic: true`, thresholds, history | `tests/fixtures/extraction_golden/manifest.json`; `tests/test_extraction_golden.py:8-12,36-40`; `5b169dac`; `450cbd6c`; `docs/agentic/eval-cards/extraction.md` |
| Verification endpoints and bulk path | `api/observations.py:204-212,458-711`; `api/documents.py:1338-1372`; `VerificationWorkbench.tsx:526-538,958-967` |
| Trends have no verified filter; decision D4 | `api/observations.py:729-844`; decisions file:16; claims-ledger row C2 |
| FHIR export filters, redaction, no codes, no validator | `modules/fhir_export.py:49-152,321-433`; `api/export.py:1393-1420,1506,1599,1635` |
| Classifier rules; classification does not gate lab extraction | `modules/document_classifier.py:44-90`; `api/documents.py:536-600,1000-1004` |
| No bounding box written | `modules/extract.py:697,892`; `api/documents.py:719`; `80b33bdf` |
| Migration chains 19 and 3, linear | Alembic `ScriptDirectory` on both chains; claims-ledger row H8 |
| Tracker row "zero structured ingest" already false | `docs/agentic/recurring-failures.md:363-368` |
| Test subset: 871 tests, 869 passed, 1 failed, 1 skipped | E.3.15 |
| May reconstruction | `9a560f04` and the commits in B.7 |

### F.9 Part II-B: commands and claim to source

Run from the repository root. `R=origin/main`, `P=src/backend`. Steps marked "export" run from a clean copy: `git archive origin/main scripts src/backend config | tar -x -C "$W/tree"`, then `cd "$W/tree/src/backend"` with `TEST_MODE=1` and a Python 3.11 environment with `requirements.txt` minus `llama-cpp-python` and `sentence-transformers` (CPython 3.11.18, no model files, no Ollama daemon, no Hugging Face access).

| Check | Command | Result |
| --- | --- | --- |
| Head and count | `git rev-parse --short origin/main; git rev-list --count origin/main` | `d9c46952`; 4027 |
| File sizes (E.4.1) | `git show origin/main:src/backend/<file> \| wc -l` | 149, 89, 400, 322, 262; `scripts/legacy_cite_eval.py` 382 |
| `llama_cpp` imports | `git grep -n -E "^\s*(from llama_cpp\|import llama_cpp)" origin/main -- src/backend ':(exclude)src/backend/tests'` | `llama_cpp_provider.py:39`, `:47`; `model_selector.py:456` |
| Facade callers | `git grep -n -E "get_model_runner\(\|ModelRunner\(\|get_provider\(" origin/main -- src/backend ':(exclude)src/backend/tests'` | 19 lines; callers listed in E.4.1 |
| External runner call sites | `git grep -n "get_runner_for_request\|ExternalModelRunner(" origin/main -- src/backend`; `git grep -l -i "external_runner\|ExternalModelRunner\|break_glass" origin/main -- src/backend/tests` | `assistant.py:1151-1152`, `interpretations.py:634-636`; ten test files |
| Tier tables | `git show origin/main:src/backend/modules/model_selector.py > ms.py`, then `ast.parse` and `ast.literal_eval` on the `TIER_MODEL_CONFIG` and `TIER_FALLBACK_ORDER` assignments | Six entries; three marked PLACEHOLDER |
| Recommended tier (E.4.6) | export; call `get_recommended_tier_from_hardware(ram, disk, vram)` for the seven profiles | E.4.6 table |
| Active tier | export; fake database for a 16 GB CPU-only profile; the active-tier lookup (`model_selector.py:339-375`) with a settings row (`preferred_tier="low"`) and without | `low` with a row; `mid` without |
| Ollama guard | export; set `OLLAMA_BASE_URL=http://192.168.1.10:11434 LLM_PROVIDER=ollama`; call `_assert_localhost(settings.ollama_base_url)`; stub `OllamaProvider.is_available`; call `get_provider(force_new=True)` and print `_base_url` | Guard refuses; provider `_base_url` is `http://127.0.0.1:11434` |
| GGUF discovery | export; three empty files named `qwen2.5-0.5b-instruct-q4_k_m.gguf`, `microsoft_Phi-4-mini-instruct-Q4_K_M.gguf`, `gemma-4-e4b-it-Q4_K_M.gguf`; `LlamaCppProvider(model_path=None, n_ctx=4096, n_gpu_layers=N)._find_model_path()` | N=0 Phi-4-mini file; N=1 Gemma file |
| `chat_format` | `git grep -n chat_format origin/main -- src/backend/core src/backend/modules src/backend/api docs/model_tiers`; `git show --stat 0e9c6b2` | Two docstring mentions in code; `README.md:30` in docs; 2 files, 111 insertions, 5 deletions |
| Agent default; pin | `git show 37655659 -- src/backend/modules/agent/settings.py \| grep AGENT_ENABLED_DEFAULT`; `git grep -n "llama-cpp-python" origin/main -- src/backend/requirements.txt` | `False` to `True`; pin `0.3.35` at line 83 |
| Embedding pin | export; `from modules.embeddings import EMBEDDING_FILE_SHA256, EMBEDDING_REVISION; print(len(EMBEDDING_FILE_SHA256), EMBEDDING_REVISION)`; `git grep -n "models/embeddings" origin/main -- .gitignore` | 11; `1110a243...4d41`; `.gitignore:98` |
| Five failing tests | export; `python -m pytest tests/test_embedding_bundle.py tests/test_rag_pipeline.py -q -p no:cacheprovider` | `5 failed, 61 passed in 2.15s`; exit 1 |
| RAG anchors | `git grep -n "citation_pattern = \|def validate_response\|top_k: int = 10\|\[cite:{c}\]" origin/main -- src/backend/modules/rag.py`; `git grep -n "0\.6" origin/main -- src/backend/modules/rag.py` | Lines in E.4.10; 0.6 only in a comment (`:962`) |
| Agent package makes no model call | `git grep -n -i "runner\|generate_async\|get_provider\|LlamaCpp\|ollama" origin/main -- src/backend/modules/agent`; `git show origin/main:src/backend/modules/agent/guardrails/classifier.py \| grep -n "no LLM call"` | Docstrings only; `classifier.py:93` |
| Agent gate | export; `python scripts/agent_eval_gate.py` from the export root; `git ls-tree -r --name-only origin/main -- src/backend/tests/agent/golden \| sed 's\|.*/\|\|; s\|-.*\|\|' \| sort \| uniq -c` | Exit 0, "All 74 golden cases passed"; abstain 14, advice 15, grounded 18, injection 10, mixed 11, phi 6 |
| Legacy gate | export; `python scripts/legacy_eval_gate.py` from the export root | Exit 0; eight golden cases |
| Question file | `git show origin/main:src/backend/tests/fixtures/legacy_cite_eval/questions_v1.json \| sha256sum` | `ecb906035db228f1af9fc2d5698fe9bf9cf0e34bbd88296b5719a8a41c0d990e`; 20 questions, 6 chunks |
| Judge code absent | `git grep -n -i "FROZEN_PROMPT\|advice_judge\|JUDGE_TIMEOUT_S" origin/main -- src scripts config`; `git cat-file -t 48a50b5` | No matches; object not found |
| No QAT | `git grep -n -i qat origin/main -- src scripts config docs/model_tiers`; `git log origin/main -G qat --oneline -- src/backend/modules src/backend/scripts config` | One match, a base64 integrity string in `src/frontend/package-lock.json:3254`; no commits |
| Manifest hashes | `git show origin/main:config/model_manifest.json \| grep -n sha256` | `null` at lines 9, 16, 23, 30, 37, 44; a hash at 51 |
| `think` and auth header | `git show origin/main:src/backend/core/llm/llama_cpp_provider.py \| grep -c think`; grep for an `Authorization` header in `ollama_provider.py` | 0; none |
| Stale-document greps | `git grep -n "phi-3\|Phi-3" origin/main -- src/backend/core/config.py src/backend/modules/hardware_detection.py`; `git grep -n "four-axis\|six axes" origin/main -- scripts/agent_eval_gate.py src/backend/modules/agent/eval/scorer.py`; `git grep -n "pp512" origin/main -- docs` | Lines cited in Appendix G; pp512 figures appear in one document only |

Spot-check commands for the judge and citation tables: `git show origin/main:docs/research/2026-10-22-judge-laya/00-README.md | sed -n '16,32p'`; `git show origin/main:docs/research/2026-11-06-judge-laya-ft/00-README.md | grep -nE '45/175|52/175'`; `git show origin/main:docs/research/2026-11-06-judge-nli-tune/00-README.md | grep -nE '15/180|1/175'`; `git show origin/main:docs/capstone-report/rsi-in-development-and-application.md | sed -n '88,97p'`. The pre-registration `f56626dd` and the commits in B resolve with `git log -1 --format='%h %ad %s' <hash>`.

| Claim | Source |
| --- | --- |
| Provider layer files and line counts | the line-count command above; `fedc5009` (2026-06-11) |
| Facade keeps the prompt API; constructor args unused; timeout returns text | `core/model_runner.py:76-79,163,199,207-219` |
| Factory singleton, Ollama fallback to llama.cpp, default `llama_cpp`, runtime switching | `core/llm/factory.py:24-76`; `core/config.py:104`; `api/model_settings.py:936-958` |
| Ollama localhost guard works; `OLLAMA_BASE_URL` not wired | `ollama_provider.py:31-34,45-59,78`; `factory.py:50`; `core/config.py:115-117` |
| No Ollama auth header | `docs/04_local_models_inference_plan:23-27` |
| GGUF discovery order | `llama_cpp_provider.py:99-129` |
| `chat_format="auto"` removed (source read: `"auto"` finds no handler, so chat calls raise; I did not run a GGUF) | `0e9c6b2` |
| Integrity advisory; no chat tier hash pinned | `model_integrity.py:15-18`; `config/model_manifest.json` |
| Phi-4-mini file downloaded and hashed (doc-reported; the Hugging Face listing matches the recorded size and SHA-256; I did not hash the file) | `docs/reviews/2026-10-28/qwen3-4b-tier.md:77` |
| External runner: providers, default off, Fernet keys, strict redaction, break-glass audit | `core/external_runner.py:40-93,95-144,147-188,252-317,341-449`; `models/model_settings.py:79-82`; decisions file:22 |
| Agent does not use the runner | `modules/agent/guardrails/redaction_gate.py:5-31` |
| Six tiers, three PLACEHOLDER, fallback order, settings API accepts three names | `model_selector.py:45-136`; `api/model_settings.py:127-141` |
| CPU default answer "A and B" and merge | decisions file:397; `queue.md:559`; PR #315 `b48d6b5` |
| Phi-4-mini REJECT, Qwen3 WATCH, Gemma ADOPT note | `docs/capstone-report/research/03-rag-local-llm.md:142-175` |
| Recommended tier by RAM | `hardware_detection.py:29-40,339-361` |
| Active tier `low` with a row, `mid` without | `model_selector.py:228-252,328,339-375,804`; `models/model_settings.py:45-47`; `api/model_settings.py:361` |
| Unknown tier falls back to low-then-template; `ensure_model_available` downloads `low` | `model_selector.py:421-435`; `core/model_runner.py:113-132` |
| Machine and judge-on-CPU numbers (doc-reported) | `docs/reviews/2026-10-28/qwen3-4b-tier.md:10-16,22-44,62,151-205` |
| `num_ctx` verification | `docs/reviews/2026-10-27/kv-numctx-verify.md:10-32`; decisions file:378 |
| Legacy citation baseline, question-file hash, earlier run | `docs/capstone-report/rsi-in-development-and-application.md:89-98,115` |
| Embedding model, revision, 11 pinned files, local-only load, fail closed | `modules/embeddings.py:16-35,135-185,259-273`; `core/config.py:121,126`; `rag.py:28-30,672-674` |
| Embedding fetch in CI; gitignore; W-8 merge | `ci.yml:126-128,382-384,517`; `.gitignore:98`; `26106ee3`; `bec53ba6` |
| 0.7 is a test assertion, not a cutoff; plan forbids lowering | `tests/test_rag_pipeline.py:268-269`; W-8 plan line 28 |
| NLI model pinned; off by default | `model_manifest.json:47-51`; `embeddings.py:72-113`; `config/.env.example:91-94` |
| Cite schema, renderer, withheld output | `rag.py:139-167,1391-1460,1484-1514`; `7a84ea19`, `1abdf517`, `d2260752`, `d13b9a5a`; PR #185 `5750a97d` |
| `validate_response` checks; thresholds 0.6 and 0.75 | `rag.py:888-985`; `api/assistant.py:226,231,239,262`; `faithfulness.py:55` |
| Retrieval scan and tripwire | `rag.py:582-699`; `research/03-rag-local-llm.md:181-187` |
| Agent path default and fallback; no model call | `37655659`; `api/assistant.py:1177-1254`; `plan.py:8`; `draft.py:137-353`; `classifier.py:93` |
| Agent gate; legacy gate | `scripts/agent_eval_gate.py`; `scorer.py:117-135`; `ci.yml:278-328`; `scripts/legacy_eval_gate.py:10-23` |
| `legacy_cite_eval.py` runs only by hand | `legacy_cite_eval.py:1-30` |
| Judge design; thinking-model failure | `judge-README:53`; decisions file:389 |
| Fine-tuned Laya, three seeds; latency | `docs/research/2026-11-06-judge-laya-ft/00-README.md:406-473`; `f56626dd` |
| NLI tuned as judge | `docs/research/2026-11-06-judge-nli-tune/00-README.md:16-23,279-288` |
| Advice judge not on `main`; parked; merge waits | the judge-code command above; `queue:264`; decisions file:622 |
| Recorded bounds for the judge | decisions file:125 |

### F.10 Part III-A: commands and claim to source

Asclexis (`origin/main` at `d9c46952`):

```
git rev-list --count origin/main                                   # 4027
git log origin/main --format=%ad --date=format:%Y-%m | sort | uniq -c
git log origin/main --format=%B | grep -i -c '^co-authored-by: Claude Haiku 5.5\b *<'   # 279
git log origin/main -i --grep='Co-Authored-By: Claude Haiku 5.5' --format=%s            # prefix counts
git log origin/main --author='^Claude <' | wc -l                   # 364
git log origin/main --format=%an | sort | uniq -c
git log origin/main --merges --format=%ad --date=format:%Y-%m | sort | uniq -c
git log origin/main -i --grep=codex | wc -l                        # 78
git log origin/main -i --grep=codex --format=%B | grep -i -c 'co-authored-by.*codex'   # 0
git log -1 --format='%h %ai %s' 5c72b102 0d430d98 f85adcb3
git grep -n -E "(model|effort): ?['\"][a-z]+['\"]" origin/main -- .claude/workflows
git grep -i -E 'smartmatch|smart-match|smart match' origin/main    # no output
```

SmartMatch (in the clone): `git rev-list --count HEAD` (2,304); `git log --format=%B | grep -i -c '^co-authored-by:'` (1,614 lines on 1,614 commits); `git log --format=%an | sort | uniq -c`; `git log --reverse -- <path>` for the artefact dates.

GitHub (search API, 2026-11-24): `gh api -X GET search/issues -f q='<q>' -f sort=created -f order=asc -f per_page=100 -f page=<N>`, with `<q>` one of `repo:fwang7362-ux/IA-Smart-Match-Revamped is:pr`, `repo:{owner}/{repo} is:pr` (the Asclexis repository), `repo:fwang7362-ux/IA-Smart-Match-Revamped is:issue`. Page counts 4, 7 and 1; items 360, 684 and 81. Cross-checks with `per_page=1` give merged 336 and 663, closed 355 and 674, matching the paged counts. Caveats: the search index can lag live state by minutes; `comments` is issue-level only; merge time is `merged_at` minus `created_at`, excluding open and unmerged PRs; weekday and week buckets are UTC; labels are as of fetch; `performed_via_github_app` is the only automation marker and every value seen is the Claude app.

| Claim | Source |
| --- | --- |
| 4,027 commits from 2025-12-28 | `git rev-list --count origin/main` |
| Per-month commits and trailer shares; 2,685 trailered; 2,673 Claude, 9 Cursor-only, 3 Devin-only | `git log` by month; per-commit split of `%B` for `co-authored-by:` |
| Codex never a trailer; 78 commits mention Codex | `git log origin/main -i --grep=codex` |
| 364 authored "Claude", 06-23 to 10-21; `Claude-Session` on 267 commits | `git log --author='^Claude <'`; `git log` for the link trailer |
| 27 Claude-trailered commits in January to February; "100% human" statement | `audit/2026-09-25/Devin-Audit-report.md:167`; `8f455663` |
| Tier table, aliases, reviewer rule | `docs/agentic/orchestration.md` section 1; `RUNBOOK.md:25` |
| Three routing rows | decisions file:421,432,433 |
| Routing commits and times; PR #340 and #408 | `git log -1 --format='%h %ai %s'`; `docs/plans/2026-10-28-followups-plan:453` |
| Workflow settings and review cap | `git grep` in `.claude/workflows`; `build-item.js:10` |
| Codex role, 51 rounds, 15 plans, partial-progress commits, substitutions | `docs/reviews/2026-09-27-swarm/reviewer-log.tsv`; `1bdad2c5`, `f1159b89`, `2ffefdcc`; decisions file:173,247,315; `f14c7691`; `f3f2bddd` |
| Devin record and connection failures | `audit/2026-09-25/waves/wave-4-L0-notes.md:35`; `wave-4.md:47`; `handoff-2026-10-12-wave5.md:51`; three Devin trailers |
| Cursor interim session | `docs/plans/2026-10-24-session-handoff.md:11`; eight October trailers |
| 613 decision rows, 444 "yes" (a label-based count gives 621 and 440; C.1) | decisions file table; R30, R31 |
| Recorded merge-permission text (not a standing grant) | decisions file:206,246,438,465 (also 524, 618) |
| Harness speed-up measurement | `docs/plans/2026-11-01-harness-speedup-plan:13-16` (read, not re-measured) |
| Failure-catalogue first date 2026-08-04 | `7e985e69` |
| SmartMatch: 2,304 commits, month split, last commit `1c77bc8a`; 1,614 trailered; trailer table; author names | `git rev-list`, `git log` in the clone |
| SmartMatch README, factors, GloVe, no hosted LLM, 27 ADRs, `make check`, four workflows | `README.md:1-20`; `docs/architecture/decisions/`; `Makefile:126-127`; `.github/workflows/`; `build.yml` |
| PR and issue metrics for both repositories | GitHub search API, 2026-11-24 (queries above); E.5.6 to E.5.8 |
| 60 of 81 issues in 01:09 to 01:14 UTC on 2026-10-03, all my login; 12 App-created issues on 10-05 under a teammate's login | GitHub search API issue listing (created\_at, user and app fields) |
| SmartMatch first harness artefact dates; memory ledger 2026-08-24 | `git log --reverse -- <path>` in the clone (E.5.9) |

### F.11 Part III-B: commands and claim to source

Run against a full clone.

```
git rev-list --count origin/main                                  # 4027 at d9c46952
git log --oneline origin/main -- CLAUDE.md | wc -l                # 149
git log --oneline origin/main -- AGENT.md | wc -l                 # 151
git show origin/main:CLAUDE.md | wc -lc                           # 89 lines, 8802 bytes
git show origin/main:AGENT.md | wc -lc                            # 124 lines, 13833 bytes
git ls-tree -r --name-only origin/main | grep -c SKILL.md         # 36
git show <commit>:.claude/agents/windows-bootstrap-engineer.md | grep ^model
git log origin/main --grep='^Merge pull request' --format=%s | wc -l                 # 655
git log origin/main --since=2026-10-01 --grep='^Merge pull request' --format=%s | wc -l   # 639
git log origin/main --since=2026-10-01 --grep='^Merge pull request' --format=%s | grep -cE 'from [^/]+/docs/'   # 249
git log origin/main --since=2026-10-01 --grep='^Merge pull request' --format='%an|%cn' | uniq -c
git show <commit>:docs/agentic/recurring-failures.md | grep -cE '^## [0-9]+\.'       # 8 at 7e985e69, 24 at d64c3d37
git show origin/main:.claude/workflows/<file>.js | wc -l
git show origin/main:.claude/workflows/build-item.js | sed -n 78,79p
git grep -c -F "$(basename $D)" origin/main -- src scripts .claude/mods
grep -c AskUserQuestion $D           # 458
git log --follow --format=%h origin/main -- skills/<name>/SKILL.md
git log --diff-filter=D origin/main -- .claude/skills skills       # no deletions
gh api repos/{owner}/{repo}/branches/main/protection               # live; seven contexts, strict false, enforce_admins true
gh api -X GET search/issues -f q='repo:{owner}/{repo} is:pr is:merged' -f per_page=1   # total_count 663 on 2026-11-24
gh run list --workflow=ci.yml --limit 200 --json status,conclusion,event,headBranch,createdAt,updatedAt   # live
```

The 642 merged-since-2026-10-01 figure is the 663 total filtered on `merged_at` over the paged search results. Live CI figures change with each run and cannot be reproduced later.

| Claim | Source |
| --- | --- |
| Layer table: first commits and sizes | `git log --diff-filter=A` on each path; `git show origin/main:<file> \| wc -lc` |
| `CLAUDE.md` 149 commits, `AGENT.md` 151; monthly sizes | `git log origin/main -- CLAUDE.md AGENT.md`; E.6.2 |
| Design-intent quote; password-hash incident | `cb031c77` message |
| Claim removed before subagents built | `7b2ff1fc` message; `9345cc3d` |
| 21 against 24 failure modes; 8 at `7e985e69` | `CLAUDE.md:56`; `recurring-failures.md:17,727`; E.6.17 |
| Four disagreeing ask-first lists | `CLAUDE.md:8`; `.serena/project.yml:88-93`; `build-item.js:78`; `rsi-loop.js:41-55` |
| Skills vendored because user-level skills do not reach cloud sessions | `9169c3ee` message |
| "Do not add a 37th skill" | `docs/research/2026-09-08/11-harness-engineering.md`, `865c87c3` |
| Skills licence gap | `.claude/skills/README.md:3`; `THIRD_PARTY_NOTICES.md` |
| Iron Law | vendored `test-driven-development` skill, line 31 |
| Five agents, models, tools; `write_scope` unenforced; `phi_gate`; no `effort` | `.claude/agents/*.md`; `docs/agentic/harness.md` |
| Model change opus to sonnet | `9aa41609` |
| `build-item` steps; review cap 3; claim as draft PR | `build-item.js` header, `:10`; `RUNBOOK.md` |
| Style-file figures | `queue.md:711`; decisions file row at line 502 |
| One hook, three registrations, metadata only | `.claude/settings.json`; `de5b7009`; `session_log.py:1-6` |
| Serena pin and use | `.mcp.json`; `ce126e23`; `summary.json:205` |
| Duplicate `EXTRACT-DOB-MINORS` | `queue.md:1036,1224` |
| Recorded merge-permission steps | decisions file:206,246,438,452,465; C.8 |
| Seven required checks, `strict` false, `enforce_admins` true | `gh api .../branches/main/protection` (live) |
| Required set grew from five | `docs/plans/2026-11-01-harness-speedup-plan`; `ci-and-quality-gates.md:3,71`; decisions file:605 |
| Licence gate | `fd58f7ab`; `ci.yml:87-101`; `scripts/pr_licence_gate.py` |
| Token analysis | `docs/plans/2026-11-01-harness-speedup-plan:13-16`; E.6.15 |
| Docs-only skip and its cost | `92d89eee`; `d2165c7c`; E.6.9, E.6.11 |
| Commissioned review verdicts; option answers | `workflow-optimization-quiet-box.md`; decisions file:596; E.6.14, C.8 |
| harness2 dropped | the harness2 runbook in `docs/agentic/`, line 5 |
| Fast lane and focused local tests | decisions file:456; `f5234ea9` |

### F.12 Part III-C: environment, commands and claim to source

Environment: a CPython 3.11.18 virtual environment with FastAPI, SQLAlchemy, SQLCipher bindings, RapidOCR, onnxruntime, OpenCV, Hypothesis and WeasyPrint; no `llama-cpp-python`, `sentence-transformers`, `torch` or embedding bundle (the bundle is gitignored, so `git archive` omits it). 4 vCPU, 15 GiB RAM, load average about 0.5 to 2.7 (not a quiet box). Node 22.23.5 with `npm ci --ignore-scripts`; Playwright 1.58.1 without browsers; Bandit 1.9.4 in a separate scratch environment.

- `git rev-list --count origin/main`; `git log origin/main --reverse --format=%ad --date=short | head -1`; `git rev-parse --short=8 origin/main`
- Count-line history: `git log origin/main -G'collected' -- CLAUDE.md`; values `git show <commit>:CLAUDE.md`
- Collected series: `git archive <commit>` into a scratch directory, then `python -m pytest tests/ -p no:cacheprovider --collect-only -q` in `src/backend`
- Full run: `python -m pytest tests/ -p no:cacheprovider -q -rfE` with `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1`
- Failure modes: `git show origin/main:docs/agentic/recurring-failures.md | grep -cE '^## [0-9]+\. '`; `grep -c Recheck`; first appearance `git log -S'## 24.'`
- `route_client`: `git grep -l route_client origin/main -- src/backend/tests | wc -l` (96 files, 3 of them helpers); `git grep -c 'route_client('`
- Playwright: `npx playwright test --list` in `src/frontend` at each commit's own lockfile
- Gates: `python scripts/agent_eval_gate.py`; `python scripts/legacy_eval_gate.py`; `python -m pytest tests/test_extraction_golden.py`; `python scripts/security_gate.py` against synthetic reports in a scratch directory
- CI: `gh run list --workflow ci.yml --branch main --limit 200`; `gh run list --workflow nightly-gates.yml`; `gh api repos/{owner}/{repo}/branches/main/protection/required_status_checks`
- Docs: `git grep -l -i "would not notice" origin/main -- docs/plans`

The old repository path in `ci-and-quality-gates.md` returned HTTP 403 when I tried it. The former repository was `BrooklynD23/HealthCentral`; I have not re-run that request from a session that can reach it.

| Claim | Source |
| --- | --- |
| 106 count-line commits, month split, 97 values | `git log origin/main -G'collected' -- CLAUDE.md` |
| "pass" to "collected"; reason | `git show fd8984e7` |
| "\~620"; 621 collected and 620 passed at `ee8bd332` (the earlier 316 with 27 errors was a missing `python-jose`) | collect-only and a full run at that commit |
| Two-test offset; `importorskip` at `test_embedding_no_network.py:24`; added `7e39ffab` | the file and `git log` |
| Lag 236; 137 commits, 48 merges, 20 added and 25 changed test files since `d1e5c6d0` | `git log`, `git diff --name-status` |
| 24 failed / 5,323 passed / 4 skipped; groups 8 / 5 / 7 / 4 | full run (2026-11-24); failure reasons on the export and in a `git clone`; the 2026-11-26 runs are in F.15 |
| CI installs the packages in `requirements.txt` (including `sentence-transformers` and `llama-cpp-python`) and fetches the embedding bundle; Backend Tests checks out with `fetch-depth: 1`, so no history | `ci.yml:123-126`; job log of run 45127317522 |
| 186 Vitest in 32 files; 155/25 replaced | `git show 6bd5dce3` |
| Scorecard 400 / 89 / 31 / 58 | `docs/agentic/eval-cards/agentic-alignment.md:138-155` |
| 24 modes; 60 rechecks; first appearances | grep and `git log -S` on `recurring-failures.md` |
| `CLAUDE.md:56` "Twenty-one"; `7860cf3a`; `fc75e820` with grep 19 | `git show`; grep at `fc75e820` |
| 83 path tokens, 79 exist; line-citation drift (five of six) | path and line checks on `origin/main` |
| Green-suite cases | `recurring-failures.md:21-142` |
| Unconditional skips from `c430bff7`; retries | `assistant.spec.ts:182,197`; `playwright.config.ts:63`; `ci.yml:388-390,484,502,544` |
| Backup cases and dates | `1458e6be`, `842bc494`, `565f7085`, `40f590ee` |
| `route_client` numbers | `support/routes.py`; `7c90afda`; grep counts; on 2026-11-26: 93 of 240 test files mention it, 89 import it, 195 call sites |
| Security-gate fix and merge | `934a8427`; `git log origin/main --first-parent` (`9b9958c2`) |
| Gate lines, CI wiring, seven tests | `scripts/security_gate.py`; `ci.yml:206-277`; `test_security_gate.py` |
| Slot scripts, `quiet_run.sh`, `1c09d57f`, `d531d355` | `scripts/` on `origin/main` |
| Flakes and `33ebc910` | `recurring-failures.md:261-263`; `test_date_extraction.py:578-588` |
| Stillness diagnoses | `docs/plans/2026-11-11-batch-1111a-plan:79-89,117`; archived diagnoses; merges `393b57f2`, `7c7ab592`, `dddf95b5` |
| Licence gate 47/9/4; weakening detector; judge | `docs/agentic/eval-cards/agentic-alignment.md:37-101,164-253` |
| Nightly job: 12 runs | `gh run list --workflow nightly-gates.yml` |
| Required checks (live) and doc mismatch; timing job required | branch-protection endpoint; decisions file:605 |
| 182 / 17 / 1 of 200 | `gh run list` |
| HC-UIG-010 mutants | `docs/reviews/2026-11-02/stillness-nav-evidence/README.md:552-565` |
| Review archive counts | `docs/reviews/README.md` |
| Audit materials, follow-up numbers, stale items | `audit/2026-09-25/`; `ea252b47`; `modules/export.py:235` |
| AUDIT-ORDER test added 2026-10-12 | `tests/test_audit_order.py` (HC-AUD-ORD-060) |

### F.13 Part III-D: commands and claim to source

Run from a clone with `origin/main` fetched. Replace `<folder>` with each run folder under `docs/agentic/rsi-runs/`.

```
git rev-parse --short origin/main                      # d9c46952
git rev-list --count origin/main                       # 4027
git ls-tree --name-only origin/main docs/agentic/rsi-runs/
git show origin/main:.claude/workflows/rsi-loop.js | wc -l                      # 727
git show origin/main:.claude/workflows/rsi-loop.js | grep -nE "model:|effort:"
git show origin/main:.claude/mods/asclexis-rsi/hooks/rules.ts | grep -cE "^    id: "   # 7
git show origin/main:.claude/mods/asclexis-rsi/replay/cases.ts | grep -c '"id"'        # 36
git show origin/main:.claude/mods/asclexis-rsi/replay/cases.ts | grep -c '"rule": ""'  # 16
git show origin/main:docs/agentic/rsi-runs/<folder>/summary.json
git show origin/main:docs/agentic/rsi-runs/<folder>/rsi-log.jsonl | wc -l
git log origin/main --grep='#230\|#341'                 # 5f6cda63, 2a440dcb
git log -S'rsi-replay' origin/main -- .github/workflows/ci.yml   # c475ba67
git log -S'rsi-gate' origin/main -- .github/workflows/ci.yml     # a37b0bbf
git log -S'cmd_sig' origin/main                         # 11f96f67 first
git show --stat 31630e3
```

- **Tool-row counts, rates and the PR #341 split.** A short script over `git show origin/main:docs/agentic/rsi-runs/<folder>/rsi-log.jsonl`, keeping rows with `kind == "tool"`, tallying by `tool`, `ok` and `error_class`, and splitting on `ts` at 2026-10-24T10:21:51Z. On 2026-11-26 I recomputed it with an uncommitted scratch script (14,270 tool rows over the five folders); the E.8.6 recomputed column reproduces. The summaries' totals of 8,210 and 7,499 are not reproduced by their own folders' rows; the README says each covers a wider window.
- **Gate fixture.** `git archive origin/main .claude | tar -x -C <empty-dir>`, then `node .claude/workflows/tests/rsi-gate.fixture.mjs` prints `gate ok (49)`.
- **Mod validation and tests.** In the same extract: `claude plugin validate .claude/mods/asclexis-rsi` and `claude plugin test .claude/mods/asclexis-rsi`.
- **CI.** `gh api "repos/{owner}/{repo}/actions/workflows/ci.yml/runs?branch=main&per_page=8"`, then each run's `jobs` for the job named "RSI Replay": success on all eight runs, 2026-11-17 to 2026-11-23. The job has no `needs:` or `if:` (`ci.yml:546-567`).
- **PR facts.** `gh api repos/{owner}/{repo}/pulls/<n>` for #230 (merged 2026-10-24T10:02:21Z), #341 (opened 07:26:37Z, merged 10:21:51Z, body "Codex critique: unavailable"), #303, #211; `issues/150/comments` (baseline comment 6247765961) and `issues/185/comments` (quiet re-run 6270643786; contended run 6265235892 not used; comment 6284488019 (writer not stated)).
- **Rename probe (procedure).** In a scratch git repository commit `scripts/gate.sh`; on a branch `git mv` it onto `.claude/mods/asclexis-rsi/hooks/rules.ts`, change one line, commit. `git diff --name-only` lists only the destination; `git diff --numstat` shows `scripts/gate.sh => .claude/mods/asclexis-rsi/hooks/rules.ts`; `git diff --summary` shows a 95% rename. Extract `ALLOW`, `DENY`, `gateDiff` and `gateNumstat` from `rsi-loop.js` with the fixture's marker regexes and call both: each returns `{"ok":true,"violations":[]}` (git 2.43.0). On the real tree a rename onto the existing `rules.ts` lists both paths and fails both gates; it passes only when the target is absent at the base.
- **Command-signature probe (procedure).** Run `commandSignature()` from `logic.ts` unchanged on `grep -n zzprobe-word docs/x.md`: shape `grep -n ARG PATH`, `args_hash` `89dcd7940bc4`. Hashing the list `["grep","-n","zzprobe-word","PATH"]` from a guessed word gives the same value. `git grep -c -E 'cmd_sig|args_hash' origin/main -- docs/agentic/rsi-runs` returns nothing.
- **Absence checks.** `git grep -n -E 'DonatedRecord\(|donated_records\.insert' origin/main -- src/backend` finds only the model and tests; `git grep -n 'redact' origin/main -- src/backend/api/donation.py` finds nothing; a grep of `rsi.test.ts` for `redos|catastroph|backtrack` finds nothing.

| Claim | Source |
| --- | --- |
| RSI defined as a bounded, human-gated loop | `docs/capstone-report/rsi-in-development-and-application.md` section 1; `docs/plans/2026-10-10-rsi-loop-applicability-report.md` |
| First RSI documents 2026-10-10 | `834cad3c`, `4bdd10e7`; decisions file:130-133 |
| Decision rows of 2026-10-17 and Group A acceptance | decisions file:200-206 |
| Research package, 58 sources (15, 15, 13, 15), agents, markers | `docs/research/2026-10-17-rsi-opt-in-data/00-README.md:7,81-84` |
| Package merged as PR #122 | `2aea8ccc` |
| Mod and workflow merged 2026-10-17 (#127, #126, #129) | `git log --reverse origin/main -- .claude/mods/asclexis-rsi .claude/workflows/rsi-loop.js` |
| Mod functions, log row keys, append behaviour, README limits | `register.ts:17-117`; mod README; committed `rsi-log.jsonl` files |
| Session-log hook exits 0, masks outside-repo paths | `session_log.py:16-25,70-72` |
| Seven rules, one deny; rule origins | `rules.ts:25-104`; commands above |
| 36 replay cases and breakdown | `replay/cases.ts`; commands above |
| Workflow phases, models, budget | `rsi-loop.js:14,539,573,586,640,659,711` |
| Routing change, reversal and rule | `5c72b102`, `0d430d98`, `de92df53` |
| Allow list 3 paths, deny list 14, additions-only | `rsi-loop.js:36-130`; decisions file:447; `bd1267c4` |
| Exit codes agent-reported | `rsi-loop.js:488-499,649-667` |
| Codex scope, `-s read-only` comment, planning-doc statement | `rsi-loop.js:27-30`; `lane-E-privacy-gates-ci.md:886` |
| Codex unavailable on cloud | decisions file:315 |
| Codex critic non-blocking | `rsi-loop.js:669-680`; PR #341 body |
| Publish does not merge; instruction only | `rsi-loop.js:708` |
| Recorded merge-permission exception; `merged_by` | decisions file:452; GitHub REST pulls for the PRs in E.8.9 |
| Replay job `c475ba67`, no `needs`/`if`, 8 of 8 CI runs success | `ci.yml:546-567`; GitHub Actions API, 2026-11-24 |
| Gate fixture `31630e3`, CI step `a37b0bbf`, `gate ok (49)` | commits; fixture run above |
| Harness research findings; failure-catalogue leak | `docs/research/2026-10-31-harness-landscape/00-README.md`, `05-transfer-matrix.md`; decisions file:447 |
| Five folders, five executions, run table | `docs/agentic/rsi-runs/README.md:44-52`; `summary.json` per folder |
| Nothing archived after 2026-10-31 | `git ls-tree origin/main docs/agentic/rsi-runs/` |
| PR #230 and #341 details; rule `source` strings | `rules.ts:83-104`; GitHub REST pulls #230 and #341 |
| Measure stage is a baseline | `rsi-loop.js:706` |
| No tokens or cost; items 0 | `summary.json` fields `tokens_per_item`, `items` |
| Hardening changes and PR numbers | `queue.md:943,971-972`; E.8.9 |
| Advice-notes structure | decisions file:454; `rsi-loop.js:236-257` |
| Lineage and saturation not exercised | `rsi-loop.js:365-379`; committed summaries |
| Command signature and reversal | decisions file:545; `logic.ts:184,271`; probe above |
| harness2 research findings and verdict | `docs/research/2026-10-20-rrsi-harness2/00-README.md`, `01-harness2.md:16-18,48,75-77,85,88` |
| Recorded time-split decision; no held-out code | decisions file:119,324,467; absence grep |
| Evaluation harness #150, baseline table, question hash | PR #150 comment 6247765961 |
| Constrained decoding #185 and code | `rag.py:140`; `model_runner.py:39-40`; `2482732c`, `94256db6`; PR #185 comment 6270643786 |
| Recorded rows on the constrained-decoding result; metric re-score | decisions file:274,307; PR #185 comment 6284488019; PR #201 |
| Donation PR #211 on main; not-built list | `api/donation.py`; `models/data_donation.py`; absence greps above |
| Plan header "PROPOSED" | plan lines 3-8 |
| Recorded donation gate answers | decisions file:283-290 |
| Reinforcement-learning export items closed | `api/feedback.py:236-248`; `.gitignore:83`; `api/profiles.py:966-978` |
| Log content and masking; git-ignored; `git add -f` | `.gitignore:45`; `rsi-loop.js:637` |
| Regex complexity: on 2026-11-26 I timed all 84 regexes on adversarial input up to 100,000 characters; none is exponential, two are quadratic (`venv-husk`, 3.4 s on 100,000 digits; `rsi-loop.js:593`, 4.9 s on 100,000 blank lines) | `logic.ts:70,87-89`; absence grep above |

### F.14 Part IV: commands and claim to source

Run from a clone with `origin/main` fetched; `R=origin/main`.

```
git rev-list --count $R                                  # 4027
git log $R --reverse --format=%cs | head -1              # 2025-12-28
git log $R -1 --format=%cs                               # 2026-11-22
git log $R --format=%cs | sort -u | wc -l                # 116 distinct days
git log $R --format=%cs | cut -c1-7 | sort | uniq -c     # commits per month
git log $R --format=%ae | sort | uniq -c | sort -rn      # 2803 / 776 / 364 / 69 / 14 / 1
git log $R --format=%B | grep -oE 'Co-Authored-By: Claude [A-Za-z0-9. ]+' | sed 's/ *$//' | sort | uniq -c | sort -rn   # per-model lines
git log $R --format='%H%x1f%B%x1e' | python3 -c "import sys,re;d=[c for c in sys.stdin.read().split('\x1e') if c.strip()];print(len(d),sum(1 for c in d if re.search(r'(?im)^co-authored-by:\s*claude',c)))"   # 4027 2673
git log $R --format=%B | grep -oE 'Claude-Session: https?://[^ ]+' | sort | uniq -c   # session trailers
git ls-tree -r --name-only $R | grep -cE '(^|/)SKILL\.md$'                       # 36
git show $R:.claude/settings.json | grep -oE '"(PreToolUse|PostToolUse|PostToolUseFailure|SessionEnd)"' | sort | uniq -c   # no PreToolUse
git ls-tree -r --name-only $R src/backend/tests/agent/golden | grep -c json      # 74
git show $R:docs/agentic/recurring-failures.md | grep -cE '^## '                 # 24
git grep -n -E '^\s*(import|from) (httpx|requests|aiohttp|urllib\.request|http\.client|socket|urllib3)\b' $R -- 'src/backend/*.py' | grep -v /tests/   # import sites
git grep -n -E '^\s*(import|from) llama_cpp' $R -- 'src/backend/*.py'
git grep -l -i wearable $R -- src                                                # 0 files
git grep -l -iE 'garmin|healthkit|export\.xml|fitdecode|fit-tool|garmin-fit-sdk' $R -- src scripts   # 0 files
git ls-tree --name-only $R src/backend/migrations/profile/versions/              # head 019_export_artifacts
git log -1 0e9c6b25                                                              # chat_format removal
```

Test counts: `git archive $R | tar -x -C <fresh dir>`; in a fresh Python 3.11 virtual environment with pytest 9.2.0, `python -m pytest tests/ -p no:cacheprovider --collect-only -q` from the archive root (5,350) and from `src/backend` of an archive containing `src/backend` only (5,215 and 14 errors). Pull-request figures: `gh api -X GET search/issues -f q='repo:{owner}/{repo} is:pr' -f per_page=100 -f page=N`, merged and closed totals cross-checked with `per_page=1`; the numbers are as of 2026-11-24, and the merged total of 663 was re-read on 2026-11-26.

| Claim | Source |
| --- | --- |
| 4,027 commits; first 2025-12-28, last 2026-11-22; 116 distinct days; 329-day span | commands above |
| 2,673 of 4,027 (66.4%) with a Claude co-author trailer; per-model sum 2,662; 2,683 lines | commands above |
| 3,662 / 364 / 1 commits by author group | `git log $R --format=%ae`, grouped by address |
| 663 merged PRs, open-to-merge median 2.1 h, p75 10.8 h, p90 26.1 h, 37.3% within 1 h; October 393, November 249 | GitHub search API, 2026-11-24 (E.9.4) |
| 18 build-item runs, about 12.7 agent-hours, 10.8M tokens | `docs/plans/2026-10-15-build-program/queue.md:977` |
| Test counts 5,350 / 5,215 + 14; baseline 5,114 | `CLAUDE.md:30`; E.7.1 |
| 24 recurring-failure sections; 36 skills; 74 golden cases | commands above |
| No `PreToolUse` hook | `.claude/settings.json` at `d9c46952` |
| Gate checks paths and extensions only | `docs/agentic/harness.md:29-45` |
| Four HTTP-client import sites; Ollama refuses non-local URLs | E.9.10 |
| P6-ORPHAN-SYNTH wording | decisions file:460 |
| Wearables, Garmin, HealthKit, FIT: no code in `src` or `scripts`; plan PROPOSED | greps above; `docs/plans/2026-10-13-wearables-00-program.md:5,26` |
| Donation recall and follow-up | decisions file:355,427 |
| FIT decoder choice and measurements | `docs/capstone-report/fit-decoder-journey.md`; `docs/research/2026-10-22-fit-decoder/00-README.md:173` |
| Wearables plan shape | `docs/plans/2026-10-13-wearables-00-program.md` sections 5 to 7 |
| Earlier repository text says all data were synthetic (G-84) | `report-draft.md@e82eb17f` lines 96, 228 and 585 (Appendix G) |

### F.15 Commands for the 2026-11-26 re-checks

I ran these on Asclexis `d9c46952` and SmartMatch `1c77bc8a`, on Python 3.13.18 without the optional ML packages unless stated.

```
(cd src/backend && python -m pytest tests/ --collect-only -q -p no:cacheprovider | tail -3)   # 5350; 5352 with sentence-transformers
(cd src/backend && HF_HUB_OFFLINE=1 python -m pytest tests/ -q -p no:cacheprovider -rf)    
(cd src/frontend && npm ci && npx tsc --noEmit && npx vitest run)                              # 1451 passed, 88 files
(cd src/frontend && npx playwright test --list | tail -2)                                      # 847 tests in 39 files
(cd src/frontend && HC_E2E_CHROMIUM_PATH=/usr/bin/google-chrome HC_E2E_BACKEND_PYTHON=$(realpath ../backend/.venv/bin/python) npx playwright test --project=chromium --reporter=list)   # 833 passed, 9 failed, 3 skipped
python3 scripts/agent_eval_gate.py; python3 scripts/legacy_eval_gate.py                        # 74 and 8 cases; both PASS
claude plugin test .claude/mods/asclexis-rsi; node .claude/workflows/tests/rsi-gate.fixture.mjs # 66 pass; gate ok (49)
bandit -r src/backend/ -x src/backend/tests/ -f json -o bandit.json                            # 0 high, 10 medium, 28 low
pip-audit --format=json --output=pip-audit.json                                                # no known vulnerabilities
python3 scripts/security_gate.py --bandit bandit.json --pip-audit pip-audit.json               # PASS
(cd src/backend && python scripts/download_models.py verify)                                   # 5 of 6 tier repos resolve
gh api -X GET search/issues -f q="repo:BrooklynD23/Asclexis is:pr is:merged" -f per_page=1 --jq .total_count   # 663
```

The backend suite gave 16 failed, 5,331 passed, 4 skipped; 13 failed once `rm` was on the PATH; 9 failed, 5,340 passed, 3 skipped on Python 3.11.18 with the ML packages. The five failures `CLAUDE.md` names occur in all three; the weights host was blocked, so I have not confirmed they pass with the model. Eight `ui-gates.spec.ts` stillness tests still fail on an idle rerun.

**Defects I found**, on synthetic input. From `src/backend`:

```
python -I -c "import sys;sys.path.insert(0,'.');from modules.redaction import RedactionEngine as R;print(R('strict').redact('patient Jane Doe MRN: A1234567').text)"   # [NAME-REDACTED]: A1234567
python -I -c "import sys;sys.path.insert(0,'.');from modules.agent.guardrails.classifier import classify_advice as c;print(c('My LDL is 162, what drug would you suggest for it?'))"   # is_advice_seeking=False
python -I -c "import sys,io,json,asyncio;sys.path.insert(0,'.');from modules.extract import ExtractModule as E;from tests.support.minimal_pdf import minimal_pdf as m;d=[x for x in json.load(open('tests/fixtures/extraction_golden/manifest.json'))['documents'] if x['id']=='lab_04'][0];print([(o.ref_low,o.ref_high) for o in asyncio.run(E().extract_from_pdf(io.BytesIO(m(d['pages'])),'lab_04')).observations if 'LDL' in o.analyte_raw])"   # [(100.0, None)]
```

- Strict redaction leaves the identifier after "MRN:"; I did not change `redaction.py`.
- `/export/questions` returns SSN, MRN, phone and name verbatim (tested through `route_client`).
- The FHIR bundle fails the R4 schema with 3 errors (`jsonschema` 4.x against `https://hl7.org/fhir/R4/fhir.schema.json.zip`): `DocumentReference` lacks `content`; `Encounter.class` carries `text`.
- On 30 fresh advice and 20 injection phrasings (a probe script kept outside the repository), the classifier missed 25 and the patterns caught 0.

`<local-scripts>` names my folder of probe scripts kept outside the repository.

**OCR and classifier** (probe scripts kept outside the repository: `gen_pages_seeded.py`, `eval.py`, `d18.py`; `D` is an absolute path):

```
python <local-scripts>/facts/02a-scripts/gen_pages.py D/pages                                    # seed 1000+i per page
(cd src/backend && OCR_ENABLED=true OCR_THREADS=1 python <local-scripts>/facts/02a-scripts/product_eval.py D)   # 129 of 140 found
```

With the seed base in `random.Random(1000+i)` set to 2000, 3000 and 4000 the product path found 366 of 420 (87.1%); with `modules.extract._remove_ruled_lines = lambda g: g` 323; with `modules.extract._rapidocr_engine = lambda: None` (Tesseract) 238. The document classifier was right on 42 of 57.

**SmartMatch**, in its clone (local PostgreSQL 16, no Docker):

```
pytest --collect-only -o addopts="" -q | tail -1                                               # 12474 tests collected
make check VENV=<venv>                                                                         # exit 0; nine gates
SMARTMATCH_DATABASE_URL=postgresql+psycopg://smartmatch:smartmatch@localhost:5432/smartmatch pytest tests/ -m integration -o addopts="-q" -rfEs   # 1 failed, 3514 passed, 22 skipped
git grep -n -i -E "precision@|recall@|ndcg@|hit.rate" 1c77bc8a -- '*.py'                       # no output
git grep -n "Nothing in this repository is deployed" 1c77bc8a -- docs/operations/deploy-runbook.md
git rev-list --count 1c77bc8a --author='Danny Tran' --author='DangT' --author='Dang Tran' --author='dangt' --author='Danny'   # 2215 of 2304
```

The integration lane needs a superuser role (`CREATE ROLE smartmatch LOGIN PASSWORD 'smartmatch' CREATEDB`, `ALTER ROLE smartmatch SUPERUSER`, `CREATE DATABASE smartmatch OWNER smartmatch`, `cd db && alembic upgrade head`). Its one failure is a test whose clock is frozen at 2026-11-02. No matching accuracy is measured; the deployment evidence is one GCE VM behind a Cloudflare Tunnel, and the load-test scripts have no committed results. I ran the classroom replay locally on 2026-11-26 (three runs, 99 of 99 checks each, p95 under 0.11 s); the class VM itself is unmeasured.

## Appendix G. Repository findings

While measuring, I found places where the repository's text disagrees with itself, the history or the code, and some behaviour that is wrong. I edited no repository file; fixes are separate changes, and where a finding touches medical-adjacent behaviour or an ask-first file, I decide before anyone edits. Each count the parts quote ("fifteen", "sixteen", "twenty", "twenty-one") keeps its own scope. The scope column says which part found the row: G-1 to G-24 cover the repository and harness documents, G-25 to G-38 the data pipeline, G-39 to G-56 the ledger, product and matrix rows, G-57 to G-69 models and retrieval, G-70 to G-78 agents, SmartMatch and audits, G-79 to G-86 Parts 0 and IV, G-87 to G-89 the RSI report, and G-90 to G-97 defects and stale figures from my 2026-11-26 runs. Dated records are meant to stay dated. G-28, G-42 and G-87 are point-in-time statements that later work overtook, and nothing marks them superseded.

| # | Scope | Where | Statement or behaviour | What I found |
| --- | --- | --- | --- | --- |
| G-1 | All | `CLAUDE.md:56` | "Twenty-one failure modes" | 24 numbered sections. The repository's own rule says the stated count must equal that grep |
| G-2 | All | `CLAUDE.md:30` | Baseline 5,114 collected tests | 5,350 collected on 2026-11-26 (+236) on Python 3.11 and 3.13; 5,352 with `sentence-transformers`, whose two extra tests skip at import without it. An earlier recount gave 4,984. The line lags by design: pull requests never edit it, and the orchestrator updates it after merges (SLOT-RULE-2) |
| G-3 | III-C, I | `CLAUDE.md:30-33` | "Exactly 5 tests fail" without the embedding model | Holds only with `sentence-transformers`, `transformers` and `rm` on PATH, and an OCR download test that can reach its host. Bare Python 3.13 gave 13 failures (16 with `rm` off PATH); with the ML packages, 9: the five documented, the OCR test and three `dev.sh` tests that fail only for the PATH reason. The extra outcome (5,351 against 5,350 collected) is a module-level skip that `--collect-only` omits (F.4). I could not fetch the model to confirm the five then pass (Appendix H) |
| G-4 | III-C | `recurring-failures.md`, sections 1, 20 | Slot default 3; security gate fixed "2026-11-06"; one `\|\| true` remains | Default is 6. The fix reached `main` 2026-09-29. Two `\|\| true` remain, both in cleanup (`trap`) lines |
| G-5 | III-C | `recurring-failures.md`, sections 3, 9 | Line citations and grep recipes; "\~620 ... roughly double" for June | Five of six sampled citations moved, and recipes print different lines. The June figure was right: at `ee8bd332` 621 tests collect and 620 pass. My first count (316 collected, 27 errors) was one missing package, `python-jose`. "Roughly double" fits the later months |
| G-6 | III-B, III-C | `ci-and-quality-gates.md` | Six (and five) required checks, G3 not required; an API example under the former repository name | Seven required checks, G3 added 2026-11-12. The former path returned HTTP 403 when I tried it |
| G-7 | II-B, III-C | `evals.md`, eval 2 | With no embedding model, one named test fails | `CLAUDE.md` and `AGENT.md` name five |
| G-8 | III-C | A dashboard and a swarm note | "155 Vitest / 25 Playwright" | No commit contains it. At `d9c46952` Vitest runs 1,451 tests in 88 files, all passing; Playwright lists 847, and 833 of the 845 in `chromium` passed (3 skipped, 1 load flake, 8 stillness fixtures failing). Ledger row H2's 186 and 30 are older still |
| G-9 | III-C | `docs/reviews/README.md` | "Last Updated: 2026-10-14" | Its folder list includes `2026-10-16/` |
| G-10 | III-B | `harness.md` | The loop points at `feature_list.json` and `progress.md` | The live backlog is `queue.md`. Both files last changed 2026-10-22; `feature_list.json` has 27 items (19 completed, 1 in progress, 7 pending) |
| G-11 | III-B | `queue.md:50` | "Totals: 51 items. 7 ready now ... now 62" | 408 rows under 49 headers (360 done); an awk recount gave 405, which I have not reconciled. The file's own text is stale |
| G-12 | III-B | `queue.md:1036`, `:1224` | One id each | `EXTRACT-DOB-MINORS` appears twice. `queue_drift.py` prints duplicate ids but does not count them as drift (lines 20, 179) |
| G-13 | III-B | `CONTRIBUTING.md:139` | `feature/` branch prefix | 0 uses; `feat/` has 89 |
| G-14 | III-B | `queue.md:44` | "3 machine-wide slots on the 22 GiB WSL box" | `pyslot.sh` defaults to 6 and records 24 logical CPUs and 37 GiB |
| G-15 | III-B | `build-program.js:4` | `min(16, CPUs - 2)`, "about 4 seen on the 6-vCPU box" | `RUNBOOK.md:213` gives `min(16, 24 - 2) = 16` and says the 4 "was never re-measured" |
| G-16 | III-B | `queue.md:48`; runbook step 8 | "Humans merge" | Rows from 2026-10-17 record agent merges |
| G-17 | III-B | `RUNBOOK.md:5` | "PROPOSED ... No owner approval is recorded here" | The label has not changed since the file was created on 2026-10-15. Seven decisions rows mention the runbook, each for a named section or role; none approves it whole. Runs follow it |
| G-18 | III-B | `CLAUDE.md:8`; `.serena/project.yml` | Five ask-first items, a different six, two more lists | The Serena list omits `redaction.py` and names a `faithfulness/` directory that does not exist. On 2026-10-17 two lint commits edited `core/config.py` and the migration `env.py` files, which lane E treats as ask-first; `CLAUDE.md` names neither, and a later commit undid it. I will not have an agent edit these ask-first files unasked |
| G-19 | III-B | `.claude/skills/README.md:3` | "Both MIT, both unmodified"; engineering-set pin `3cca18b3…` | One upstream licence file is vendored, `THIRD_PARTY_NOTICES.md` mentions neither set, and the pin is not an object in this repository. It resolves upstream, where all 55 vendored files are identical to it. The Superpowers copy records no upstream commit |
| G-20 | III-B | `mcp-tools.md` | The plan lists six tool areas and never mentions Serena | Only Serena is configured |
| G-21 | All | `.serena/project.yml:96` | `project_name: "HealthCentral"` | Renamed 2026-08-03; this file keeps the former name |
| G-22 | All | `docs/model_tiers/README.md:30` | Gemma template detected via `chat_format="auto"` | Argument removed 2026-10-22; a guard test exists |
| G-23 | All | `rsi1-opt-in-donation-pipeline-plan:5` | "Status: PROPOSED ... Build is blocked" | The donation code and migration exist, and the plan's own "Delta 2026-10-20" says every gate was answered. PR #211 (merged 2026-10-20) carries the plan's first pull request |
| G-24 | All | `Devin-Audit-report.md` | The name suggests a Devin run | No Devin record: the header describes six audit agents and an orchestrator check, and "Devin" appears only in two self-reference lines |
| G-25 | II-A | `test_extraction_golden.py:8-9` | Baseline 26 true positives, 0 false positives, 2 false negatives (recall 0.9286) | 28/0/0 since `450cbd6c`. The threshold stayed at 0.87; the eval card and run log agree with the code |
| G-26 | II-A | `modules/extract.py:909`, `:1003` | OCR rows "get base confidence 0.4" | No 0.4 base; the rule is a cap at 0.7 |
| G-27 | II-A | `pipelines.md:62-63` | Lab observations carry page and bounding-box provenance | No bounding box is ever written, so the source-highlight overlay has no data. The "page read, N rows not understood" notice the OCR research recommended is not implemented either |
| G-28 | II-A | `03-pdf-extraction-ocr.md`; `rapidocr/00-README.md` | `1,234` reads as 1.0 and `<0.5` as 0.5; pdf2image plus pytesseract; 117 of 140 found | Cells read `1,234` as 1234.0 and `<0.5` as a bound; RapidOCR is bundled; 116 of 140 with the research scoring, 129 of 140 through the product path (in-sample). Code overtook these dated notes |
| G-29 | II-A | `models/document.py:56` | Status values "(pending, parsed, verified, error)" | The code writes `pending_ocr` and `extraction_failed` and never `error` |
| G-30 | II-A | `test_visit_note_extraction.py:1-22` | 12 fixtures; n = 12, 21, 12 | The manifest has 13 fixtures and 79 labelled entities (n = 13, 22, 13) |
| G-31 | II-A | Decision rows: date priority, range order, blocker code, OCR default | "Keep earliest date"; "Keep the printed text"; a blocker code that misnames the condition; "On, patient opts in" | The document uses the minimum date and observations the labelled date. One-sided ranges are stored as `<200-`, outside the row's stated case. `tesseract_missing` still misdescribes the condition, and the decision kept it. The OCR-default label is the orchestrating agent's mapping of the recorded reply "Opt in", as the row says |
| G-32 | II-A (defect) | `modules/extract.py:709-735` | A normal `(<200)` bound | Stored as a lower bound, so the value displays below range and abnormal (G-94). Decision needed: fix in the parser, and how to treat existing rows |
| G-33 | II-A (defect) | `import_structured.py:69` | CSV decimal comma `5,2` | Becomes 52.0, a silent tenfold error. Decision needed: reject or parse by locale |
| G-34 | II-A (defect) | CSV measurement | UTF-8 BOM on the `Analyte` header | Zero observations, and the document is marked parsed. Decision needed: strip the BOM |
| G-35 | II-A (defect) | `extract.py:518-523`; `documents.py:730` | Observation date and document date | They disagree, so a chart point and its document can show different dates. Decision needed: which rule the observation follows |
| G-36 | II-A (defect) | Page 05 of the OCR set | OCR digits | Chloride 98 stored as 86, with no marker beyond the common 0.7 cap. On 30 fresh pages, 5 of 366 values found were wrong, each silently (Chloride 98 as 86, BUN 9 as 6). Decision needed: mark digit-level uncertainty |
| G-37 | II-A (defect) | `modules/extract.py:706` | `1,234` in a text-layout row | Dropped silently, with no skip reason. Decision needed: allow the comma in the number pattern |
| G-38 | II-A (defect) | `modules/normalize.py` | `leukocyte count` | Not a synonym: stored as `leukocyte_count`, category other, absent from the white-blood-cell trend. Decision needed: add the synonym |
| G-39 | Ledger | `claims-ledger.md:68` (H6) | `.claude/settings.json` "stays ignored and absent" | Committed 2026-10-10 with three hook events. The verdict (no PreToolUse PHI hook) holds; the file description does not |
| G-40 | Ledger | `claims-ledger.md:66` (H4) | "CONTRADICTED, fix exists, unmerged", then "fixed on main" | On `origin/main` the scanner fails closed; the verdict text is out of date |
| G-41 | Ledger | `claims-ledger.md:36` (C11) | Export artifacts live in process memory only | The FHIR route writes and reloads a database table (migration 019) |
| G-42 | Ledger | Row H8 | 12 profile revisions, then 18 | 19, as the row's own 2026-11-11 re-verification says. Dated records |
| G-43 | Ledger | Cites of `external_runner.py`, `model_settings.py`, `rag.py:793` | Older line numbers | `use_external_api` is at `model_settings.py:79`, `validate_response` at `rag.py:888`. Read ledger cites with their commit |
| G-44 | Ledger | Rows C16, C17 | Vaults keyed "when SQLCipher is available"; backup scoping | The Windows launcher now refuses by default. A synthetic two-profile backup held only that profile's rows in its plain-SQLite master copy (E.2.15) |
| G-45 | Ledger | Row H11 | "`ModelRunner` is the only LLM entry point" | Two named exceptions exist: the D12 runner and the dormant import. Name them in the row |
| G-46 | I | `database_encryption_required` | Reads like master-database encryption | The master stays plain SQLite; the flag guards SQLCipher presence for vaults |
| G-47 | I | `core/auth.py:300-313` | `get_profile_db_session` docstring says 403 | The code raises 401. An ask-first file, not edited |
| G-48 | I | `feature_list.json` | Doctor summary `:601`; HC-M02 winget lines | Stale: now `:611`, and the winget prompt is at `dev.ps1:409-448` |
| G-49 | Matrix | Row AUD-02 | Four profile routes unaudited | All 13 audited |
| G-50 | Matrix | Row MIG-03 | Foreign keys "set nowhere" | On for both engines (`core/database.py:46-71`) |
| G-51 | Matrix | Row PRIV-08 | Export artifacts not persisted | Vault row plus memory (migration 019) |
| G-52 | Matrix | Row KEY-08 | Windows vaults cannot be keyed | Pinned wheel and a refusing launcher |
| G-53 | Matrix | Rows MIG-01, MIG-02 | Profile head `012_pinboards` | Head `019_export_artifacts`; a superseded note in the matrix says so |
| G-54 | Matrix | Row PRIV-04 | Doctor summary unredacted | Strict-redacted; `/export/questions` is still open (G-91) |
| G-55 | Matrix | Header 1,381 tests; row GATE-02 1,370 | The two disagree | Both are October figures. GATE-14 (the agent gate not exiting on Windows): the gate exits 0 in 4 seconds on Linux, and I have not re-run it on Windows (Appendix H) |
| G-56 | Matrix | `specs-compliance-matrix.md:33` | Scorecard: 32 tested, 18 partial, 15 gap, 78 rows | Row statuses count 3 enforced, 36 tested, 6 implemented, 17 partial, 12 gap, 2 awaiting my decision (E.2.12), 1 contradicted, 1 unknown, and seven rows are stale (G-49 to G-53); the scorecard line is stale |
| G-57 | II-B | `04_local_models_inference_plan` | Phi-3 Mini tiers, bge and e5 embeddings, an open default decision, a local auth token required | Phi-4-mini is `mid`, the embedding model is MiniLM, and there is no authorization header (E.4.3, E.4.13). Mark the document historical |
| G-58 | II-B | `core/config.py:91`; `hardware_detection.py:33` | Default chat model `phi-3-mini` | Still the first GGUF search pattern and a health-output label. Update config and comment |
| G-59 | II-B | `.env.example:166` | Non-local Ollama URLs "refused at startup" | The variable never reaches the provider, and startup does not check it (E.4.3). Fix the example or wire the variable |
| G-60 | II-B | `research/03-rag-local-llm.md:144-148,241` | Gemma 4 "ADOPT — already adopted"; QAT GGUFs match "existing download tiers" | No `qat` in code or config. The three Gemma 4 repositories exist, though comments still call them placeholders (G-95). Correct the note |
| G-61 | II-B | same note, `:169-175` | Phi-4-mini REJECT | Phi-4-mini has been `mid` since 2026-09-09 and the CPU default since 2026-10-23. Reconcile or date the verdict |
| G-62 | II-B | Docs and `CLAUDE.md` | Tier `low` read as the default; Phi-4-mini as the CPU default | Three separate defaults exist, and a settings row forces `low` over a `mid` recommendation (E.4.6). State the three paths |
| G-63 | II-B | W-8 plan header | "PROPOSED — not executed" | W-8 merged as PR #168 on 2026-10-18. Update the status |
| G-64 | II-B | `legacy_eval_gate.py:23` | The 0.6 threshold "lives in modules/rag.py" | Set in `api/assistant.py` and defaulted in `faithfulness.py:55`; `rag.py` has it in a comment. Fix the docstring |
| G-65 | II-B | The D11 entry in the decisions file | Asks to "remove the contradictory prompt line" | The entry names no line; the W-5 plan does (`:128`, `:133`, `:134` of the earlier `rag.py`), and PR #34 removed them. The prompt now names `[cite:N]` and the two context labels (`rag.py:182-190`) |
| G-66 | II-B | `agent_eval_gate.py:59` | Banner "four-axis" | Six axes in the scorer and printed lines. Fix the banner |
| G-67 | II-B | `judge-laya/00-README.md:31` | NLI model "already bundled" | Fetched by script and gitignored. Say "fetched once by script" |
| G-68 | II-B | Row JUDGE-THINK | "B-3 works now"; zero-shot 0.362 against 0.318 | B-3 is not on `main`, and 0.362 is a model-card figure for another task. Describe B-3 as parked |
| G-69 | II-B | Research and tier notes | Gemma 4 E2B context "256K" | Configured as 8,192. One is capacity, the other the window; label which is which |
| G-70 | III-A | 2026-11-06 docs-audit row | "No Devin integration exists in this repo" | Holds for code, configuration, workflows and CI; Devin appears only in 21 documents. The runbook names Devin as a runtime, so the row is right only if "integration" means tracked configuration, which I assume |
| G-71 | III-A | Handoff notes | Codex model names | Inconsistent across notes (E.5.5) |
| G-72 | III-A | SmartMatch README | California Education Learning Lab's AI FAST Grant | The README says this (line 7). I had described it as the College of Business AI Fast Grant Initiative, a phrase found nowhere in the repository. I could not open the programme's page, so the official name is unconfirmed (Appendix H) |
| G-73 | III-A | SmartMatch README status | "Foundation scaffold, not production-ready"; four deploy-related workflows | The repository documents one GCE VM running the compose appliance (synthetic data) behind a Cloudflare Tunnel; nothing is deployed to managed cloud. Load-test scripts exist, with no committed results; my local replay on 2026-11-26 passed 99 of 99 checks in each of three runs, not on the class VM. Hosting dates and users rest on my account (Appendix H) |
| G-74 | III-A | SmartMatch commits | 12 "DangT" commits use an e-mail address the mailmap does not resolve | The mailmap maps 1,761 of the 1,773 "DangT" commits. The other 12 use one address nine edits from the nearest mapped one, so not a one-character typo; they carry Claude trailers, as do 1,433 of the 1,773. The cause is not in the repository; my account is an agent's typo (Appendix H) |
| G-75 | III-C | `audit/2026-09-25/` addendum A-7(1), A-4 | The doctor summary bypasses `modules/redaction.py`; the dashboard is untracked | Stale. Strict redaction arrived 2026-10-16, and the dashboard has been tracked since `861ab635` |
| G-76 | III-C | `audit/2026-09-25/` | The audit's biggest risk was a fail-open security gate | Accurate on 2026-09-25; fixed on `main` 2026-09-29 |
| G-77 | III-C | `ci-and-quality-gates.md:71`; `harness2-*` runbook | Branch protection read through the former repository path; a second stage sends task context to Vertex AI | The path returned 403, and I did not retry it. No commit mentions Vertex, the run archives hold no Vertex record, and the runbook says nothing in it was executed |
| G-78 | III-C | `docs/reviews` | The phrase "would not notice" in 19 plan files | 19 of the 118 plan files contain it; the other 99 do not |
| G-79 | 0 | `Devin-Audit-report.md:167` | The first era was "100% human" | The first Claude trailer is dated 2026-01-07, and 17 of 24 commits in that era carry one |
| G-80 | 0 | `2024-12-28_project-structure-setup.md` | Dated a year before the first commit (2025-12-28) | Git first records the file on 2025-12-29, already carrying that date; the history is not shallow and its one root commit is 2025-12-28. Whether the date is a typo is not recoverable |
| G-81 | 0 | June 11 breakage map | Runs on WSL, Python 3.10.12 | Conflicts with `CONTRIBUTING.md:13` ("Python 3.11+") |
| G-82 | 0 | June 11 breakage map header | "Diagnosed by: automated agent (Claude Sonnet 4.6)" | The only Sonnet 4.6 trailers are dated June 25, so the author line and the trailers record different things |
| G-83 | 0 | `ui-full-verification.spec.ts:104`; `assistant.spec.ts:93` | Real-PDF test assertions | A status-label check passes on any of four labels, and a fallback-answer pattern accepts non-answers |
| G-84 | IV | `report-draft.md@e82eb17f` | "All development and evaluation data is synthetic" | I developed and tested locally on my own uploaded lab reports (Part IV, Section 1.5). Every accuracy figure here comes from synthetic data, and cloud agents saw synthetic data only. The citation for "agent golden cases contain no patient data" covers only the extraction golden set |
| G-85 | IV | Wearables plans 00 and 11 | Name `garmin-fit-sdk`; head `012_pinboards` | The decision of record is `fitdecode`, and the profile chain ends at `019_export_artifacts` |
| G-86 | IV | `harness.md:29-45` | The patient-data gate described as protective of patient data | It is a path and extension check only |
| G-87 | RSI report | `rsi-in-development-and-application.md` (2026-10-31) | The workflow "has not yet been run"; "no Track-2 code exists"; "Track 1 is in review"; the research package "not yet merged"; the donation plan "PROPOSED" | Overtaken by merged PRs #122, #123, #150, #185 and #211, eight hardening changes recorded as answered and merged on 2026-10-31, and the answers recorded that day |
| G-88 | RSI report | same | Candidates "replayed against a set of past failures"; a sealed held-out set "the proposer never sees"; totals presented as measured; `args_hash` has "no argument values"; the report's claim that I merge every promotion | The replay set is 36 hand-written cases, and the logs hold no command text. No sealed set was built; the loop uses a time split. The summaries' totals are not reproduced by the committed logs, nor are the 2026-10-24 cluster counts (sum 363 against 130 failures), and the "after" is a baseline only (E.8.6). A bare-word reversal exposes an argument value. One exception exists for harness rows (decisions file:452). `merged_by` names my account on each sampled PR, and on #230 an agent performed the merge, so it cannot separate a click from an agent (Appendix H) |
| G-89 | RSI report | same | Omissions and references | Omitted: PR #341 was accepted with the critic unavailable, and the Codex reviewer reads repository files with no directory confinement. Two cited files have moved, one window ends at 07:18:18Z where the README says 07:29:07Z, and failure mode 11 is cited for the Codex read scope but is a different mode |
| G-90 | I (defect) | `modules/redaction.py`, strict level | A name followed by "MRN:" | `RedactionEngine("strict").redact("patient Jane Doe MRN: A1234567")` returns `[NAME-REDACTED]: A1234567`: the name rule swallows the word "MRN", so the `mrn` rule never matches. With a comma it is removed. Ask-first file, so I changed nothing. Decision needed |
| G-91 | I (defect) | `api/export.py`, `GET /export/questions` | Identifiers in a quote | A task or entity quote holding an SSN, MRN, phone and name came back verbatim through `route_client`; the handler has no redaction call, and `test_hc_eqc_003` asserts the verbatim quote. Only the CSV and JSON exports are exempt (D3). The doctor summary, visit-prep packet and FHIR export passed the same probe. Decision needed |
| G-92 | I (defect) | `modules/fhir_export.py`, `POST /export/fhir` | A bundle that meets R4 | A synthetic bundle checked against HL7's R4 JSON Schema gave 3 errors: both `DocumentReference` resources lack `content`, and `Encounter.class` carries a forbidden `text`. HL7's full validator was not run (Appendix H). The route also exports unverified medications. The importer took HL7's own examples without error but skipped observations that had a coded name and no `code.text` |
| G-93 | II-B (defect) | `modules/agent/guardrails/classifier.py`; `RAGModule.PROMPT_INJECTION_PATTERNS` | Golden advice and injection cases pass | Of 30 advice-seeking questions I wrote fresh, the classifier caught 5 and missed 25; five benign questions raised no false positive. The injection patterns caught 0 of 20 fresh phrasings. A passing gate shows no regression, not coverage. I did not run the misses end to end. Decision needed |
| G-94 | II-A (defect) | Fixture `lab_04`; `modules/extract.py` | LDL "(<100)" | Stored as `ref_low=100.0`, `ref_high=None`, text `<100-`; the other two rows checked are right. A test of the range on this repository fixture would have failed |
| G-95 | II-B | `TIER_MODEL_CONFIG`; `scripts/download_models.py` | Tier repositories and chat model hashes | `download_models.py verify`: 5 of 6 tier repositories resolve. `gemma4-12b` has no Q4\_K\_M file (only BF16, Q4\_0, Q8\_0), so that tier would fail at download. No chat GGUF has a pinned SHA-256; only the embedding and NLI models do |
| G-96 | III-A | SmartMatch README | "1,817" tests | 12,474 collected at `1c77bc8a`; the README itself says its figure predates later slices |
| G-97 | III-A (defect) | `tests/contract/test_speaker_portal_api.py:49` | Integration lane | 1 failure in 3,537 integration tests. `test_unbind_expires_only_the_speaker_row_and_clears_the_binding` freezes `utc_now` at 2026-11-02 while `accepted_at` uses the real clock, so the correct constraint rejects the row on any later date. A fixture fix; I changed nothing |

---

## Appendix H. Owner list

This is the one list of what I still have to run, find or decide. On 2026-11-26 I re-ran what a Linux sandbox without a GPU or an open network allowed. Each row is something that pass could not settle; Appendices E and F report what it did. `<local-scripts>` names my folder of evaluation and benchmark scripts kept outside the repository.

| # | Needs | What is open | What I run or do |
| --- | --- | --- | --- |
| H-1 | Clean Windows machine | `dev.ps1`, the no-Python bootstrap, the SQLCipher wheel, HC-M02 and an end-to-end recording with the real model; no CI job covers Windows | Run `.\dev.ps1`: the SQLCipher probe passes and no red banner shows. Run the recording script |
| H-2 | Windows | The agent eval gate printed PASS, then was killed at 420 s (Python 3.13.7); on Linux it exits 0 in 4 s | `python scripts/agent_eval_gate.py` under a timer; read `$LASTEXITCODE` |
| H-3 | Laptop, GPU host | The laptop's 12.4 GB, 22 GiB and 6 vCPU may be one machine; whether the Windows machine is the GPU host; whether I have a Mac; CI runner CPU and RAM (logs name only `ubuntu-26.04`) | In WSL: `nproc; free -g; cat /mnt/c/Users/<you>/.wslconfig`. On the GPU host: `nvidia-smi` |
| H-4 | GPU host, laptop | No latency, OCR timing or memory from real hardware. A stand-in with Qwen3-4B's shape peaked at 6.69 GiB at the 16,384 window, which is a proxy | From `src/backend`: `PYTHONPATH=. python <local-scripts>/todo/hardware-bench/bench_extract.py`, then `bench_embed.py`, `bench_llama.py`, `bench_ollama.py`. For the window: `Llama(n_ctx=16384, n_gpu_layers=0)` and `resource.getrusage(resource.RUSAGE_SELF).ru_maxrss` |
| H-5 | GPU host | 14.34 against 8.29 tokens per second; the 24-thread collapse | `llama-bench -m <gguf> -p 0 -n 128 -t 12 -r 3`, again with `-t 24`; llama-cpp-python at `n_threads=12` |
| H-6 | GPU host | No Gemma 4 GGUF loaded through llama-cpp-python; the 12B tier needs a repository with Q4\_K\_M (G-95); chat GGUF hashes unpinned | Load `ggml-org/gemma-4-E4B-it-GGUF` with `Llama(model_path=..., n_gpu_layers=0)`; fix the 12B repository; `python scripts/download_models.py verify`; pin each SHA-256 |
| H-7 | GPU host | The citation baseline is one run of 20 per model. The 4 uncited `qwen3:8b` answers may have been empty (scored uncited until PR #270); the 2-of-26 empty count is from the PR #262 host run. Other quantizations and an 8 GB machine untried | `cd src/backend && python scripts/legacy_cite_eval.py --models qwen3:8b gemma3:12b gemma4:e4b llama3.1:8b --out-dir <outside repo>`, keeping raw outputs; repeat per quantization and on 8 GB |
| H-8 | GPU host, accounts | No judge has run on the sealed set (B-4); the judge comparison, Laya on real labelled data and Jev are unmeasured; I could not open Jev's own documentation (the Laya card calls it a hosted API) | Run each candidate over `~/asclexis-sealed/` and record verdicts; read TypeSafe AI's documentation |
| H-9 | Weights host | The embedding weights would not download: the five model-dependent failures are unconfirmed, and chunking, embedding comparison and recall at `k` are untested | `python scripts/download_models.py embedding`, then `.venv/bin/python -m pytest tests/ -p no:cacheprovider -q`. Sweep `ChunkingConfig(chunk_size, chunk_overlap)` with two embedding models over synthetic question-to-chunk labels at `k` = 1, 3, 5, 10 |
| H-10 | API key | The external runner has run only against stubs (21 tests) | Send one request through `ExternalModelRunner`; check the audit row |
| H-11 | Quiet machine | Stillness and timing gates not run quietly: 8 `ui-gates.spec.ts` fixtures failed on a loaded box and on a production preview, cause not found (I used system Chrome 158) | In `src/frontend`: `npx playwright install chromium`, then `bash scripts/quiet_run.sh npx playwright test e2e/ui-gates.spec.ts e2e/ui-shell.spec.ts --project=chromium`; note the load |
| H-12 | My lab reports | Extraction accuracy on real reports; how often `(<200)` occurs; coded names without text in real exports; whether others' real data entered development | I label ⟦HOLD: number of real reports to label⟧ reports, then run `python <local-scripts>/todo/real_lab_eval.py --truth truth.csv --vault --source <copy of data dir> --profile <id> --docs-dir <pdfs>` with no network |
| H-13 | My vaults | Chunks per real profile against the 10,000-chunk tripwire | `SELECT COUNT(*) FROM chunks;` in each vault |
| H-14 | My machine's history | What stopped my May 2026 attempt (before `9a560f04`, synthetic text with an ISO or written-month date yielded no date); whether that gave empty trends and unusable scans; which files my sessions opened or sent out; Serena against grep; my user-level hooks and agents | Search May shell history and backend logs for date-parse errors; run `git show 9a560f04^:src/backend/modules/extract.py` on real reports; `grep -ho '"name":"[A-Za-z_]*"' ~/.claude/projects/*/*.jsonl \| sort \| uniq -c`; `cat ~/.claude/settings.json; ls ~/.claude/plugins ~/.claude/agents`; `grep -rEi 'agentshield\|phi\|redact\|hipaa' ~/.claude/settings.json ~/.claude/hooks` |
| H-15 | Other systems | OCR is identical across runs and across Python 3.11 and 3.13 on one machine; other operating systems untested | Run the same page images through RapidOCR on Windows, macOS and Linux; diff |
| H-16 | Excel, Health app | Whether Excel's "CSV UTF-8" writes a BOM; the Apple Health format details are inferred | Save as CSV UTF-8, then `xxd -l 3 file.csv` (`ef bb bf`). Export from Health and compare `export.xml` with the wearables plan |
| H-17 | Clinical reference | The 19 unit conversions (`normalize.py:39-57`) were never checked | Compare each with a published table |
| H-18 | Public pages | Trademark and registrar clearance (Asclexis; Ascletis Pharma, AsclepiX Therapeutics, Asclemed USA); the grant's official name (README: "California Education Learning Lab's AI FAST Grant"); seven snippet-only RSI sources (three Nature articles, a medRxiv preprint, an IACR ePrint, Apple's privacy page, HHS de-identification guidance) | Search USPTO, WIPO, EUIPO, UK IPO and WHOIS (a search is not clearance); open the grant page and each source; record names and titles |
| H-19 | Counsel | The legal readings (HIPAA, the FTC rule, FDA) | I ask counsel for the legal readings |
| H-20 | SmartMatch repository | Hosting, users, agent attribution in issues, my hooks and agents (on my development machines), the cause of the unmapped address (G-74) | `gh api repos/fwang7362-ux/IA-Smart-Match-Revamped/deployments`, then `.../pages`; `gh run list --repo fwang7362-ux/IA-Smart-Match-Revamped --workflow <deploy workflow> --branch main`; `gh api --paginate "repos/fwang7362-ux/IA-Smart-Match-Revamped/issues?state=all"`, grepping for attribution. I supply users and dates |
| H-21 | GitHub | Review metrics, latency and rework; bookkeeping share of merges; green PRs breaking `main`; the fast lane's time effect | `gh api repos/BrooklynD23/Asclexis/pulls/comments --paginate --jq 'length'`; GraphQL `reviewThreads`; reviews for the 663 PRs (30 first); `gh pr view <n> --json files,headRefName`; `gh run list --workflow ci.yml --json databaseId,headBranch,createdAt,updatedAt`, then `gh run view <id> --json jobs` |
| H-22 | GitHub | Whether each RSI PR was clicked or agent-merged; how #3, #10, #11, #15, #16 and #273 landed; comments behind #465, #396, #397, #402 and #529; the former repository path | `gh api repos/BrooklynD23/Asclexis/issues/<n>/events`; `gh api repos/BrooklynD23/Asclexis/pulls/<n> --jq '{merged_at,merge_commit_sha}'`, checked against `origin/main`; read the comments; `gh api repos/BrooklynD23/HealthCentral/contents/docs/ci-and-quality-gates.md` |
| H-23 | HL7 validator | FHIR was checked against the JSON Schema only (G-92) | `java -jar validator_cli.jar bundle.json -version 4.0.1 -tx n/a` |
| H-24 | Loop logs | Whether the loop ran after 2026-10-31 unarchived; the clusters behind PR #230 | `ls -l .claude/logs/rsi` on the GPU host and laptop; run the mine step on that log |
| H-25 | Paid agent runs | Not run: multi-agent against single-agent; harness against none; with and without `CLAUDE.md`; Serena; harness against new model generations; one-part and one-rule ablations. I cannot attribute the shard split (42.4 to 23.8 minutes) or the PR #341 hint (0.35% to 0.57% on comparable rows, not distinguishable) | Take 6 to 10 similar queue rows; run both arms from `d9c46952` with `/build-item {id: "<ROW>"}`. Single: `claude -p "Implement queue row <ROW> test-first and open a draft PR"` in a fresh worktree. No constitution: `git worktree add ../noconst d9c46952 && git -C ../noconst rm -q CLAUDE.md AGENT.md`. Serena: `claude -p "<task>" --output-format json`, with and without `--strict-mcp-config --mcp-config <empty.json>`. Compare review rounds, tokens, wall time and fix commits within 30 days. Ablations remove one part or rule per worktree |
| H-26 | A second reader | A second rating of the 613 decision themes; ledger rows outside Appendix D; research notes beyond the lines I quoted; the 51 Codex rounds | A second rater; a reread against the quoted figures; a recount from PR threads |
| H-27 | Me alone | Tokens and usage (cost is given by my account in Part III-B §8; `tokens_per_item` is null in all four summaries); the results of the 2026-11-16 build wave (11 PRs merged since, none tagged `[claim:...]`); reflections; my reasons for the 10-24 and 10-29 routing and for dropping Devin and Cursor (the repository has no "stopped" statement; trailers run to 2026-10-24 and 2026-11-07); whether the six name variants are all me (`git log d9c46952 --format='%an <%ae>' \| sort \| uniq -c`); the third meaning of the name; what "integration" meant in the Devin row; the 1-to-2-year adoption-lag observation; tester details; whether users open rows before bulk verify; 30 labelled PRs for the alignment judge; a human check of 355 texts; the model and effort each agent ran at | I supply these, or the report leaves them unstated |
| H-28 | My decisions | `/export/questions` and the MRN leak (G-90, G-91; `redaction.py` is ask-first); the FHIR errors and unverified medications; whether the doctor summary is verification-filtered; auditing `PUT /provider`, `GET /tiers` and `GET /download-progress` (none writes an audit row) and retention; the advice and injection guards (G-93); parser defects G-32 to G-35 and G-94; a matrix re-score; golden-set thresholds (git shows who committed the labels, not who wrote them); whether to continue the loop; the docs-only skip for the decisions file; whether `fitdecode` meets the wearables licence gate, which names `garmin-fit-sdk`; the rule for any cloud or HealthKit integration | I decide, with a recorded row where a gate depends on it |
| H-29 | Changes waiting | Licence file and notices for vendored skills (G-19); the ask-first lists (G-18); the baseline count line and these rows; committing the OCR generator and scorers (`gen_pages.py`, `product_eval.py`); HTTP tests for the 26 operations no backend test requests (document reads, care-task, pinboard, search, health, metrics); the G-97 fixture | Separate pull requests; no agent edits ask-first files unasked |

---

## Appendix I. References

[1\] Anthropic, "Hooks reference," Claude Code Docs, n.d. \[Online\]. Available: https://code.claude.com/docs/en/hooks. Accessed: Nov. 24, 2026.

[2\] Anthropic, "Introducing the Model Context Protocol," Anthropic News, Nov. 25, 2024. \[Online\]. Available: https://www.anthropic.com/news/model-context-protocol. Accessed: Nov. 24, 2026.

[3\] J. Vincent, "superpowers," GitHub repository obra/superpowers, n.d. \[Online\]. Available: https://github.com/obra/superpowers. Accessed: Nov. 24, 2026.

[4\] Oraios AI, "Serena: The IDE for your coding agent," GitHub repository, n.d. \[Online\]. Available: https://github.com/oraios/serena. Accessed: Nov. 24, 2026. (Read at raw.githubusercontent.com.)

[5\] C. E. Jimenez, J. Yang, A. Wettig, S. Yao, K. Pei, O. Press, and K. Narasimhan, "SWE-bench: Can language models resolve real-world GitHub issues?" in *Proc. ICLR*, 2024, arXiv:2310.06770. \[Online\]. Available: https://arxiv.org/abs/2310.06770. Accessed: Nov. 24, 2026.

[6\] OpenAI, "Why we no longer evaluate SWE-bench Verified," OpenAI, Feb. 23, 2026. \[Online\]. Available: https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/. Accessed: Nov. 24, 2026.

[7\] R. Aleithan, H. Xue, M. M. Mohajer, E. Nnorom, G. Uddin, and S. Wang, "SWE-Bench+: Enhanced coding benchmark for LLMs," arXiv:2410.06992, Oct. 2024. \[Online\]. Available: https://arxiv.org/abs/2410.06992. Accessed: Nov. 24, 2026.

[8\] M. A. Merrill et al., "Terminal-Bench: Benchmarking agents on hard, realistic tasks in command line interfaces," arXiv:2601.11868, Jan. 2026. \[Online\]. Available: https://arxiv.org/abs/2601.11868. Accessed: Nov. 24, 2026.

[9\] J. Yang et al., "SWE-agent: Agent-computer interfaces enable automated software engineering," arXiv:2405.15793, May 2024. \[Online\]. Available: https://arxiv.org/abs/2405.15793. Accessed: Nov. 24, 2026.

[10\] agentskills, "Agent Skills," README, GitHub repository, n.d. \[Online\]. Available: https://github.com/agentskills/agentskills. Accessed: Nov. 24, 2026.

[11\] Anthropic, "Best practices for Claude Code," Claude Code Docs, n.d. \[Online\]. Available: https://code.claude.com/docs/en/best-practices. Accessed: Nov. 24, 2026.

[12\] N. F. Liu, K. Lin, J. Hewitt, A. Paranjape, M. Bevilacqua, F. Petroni, and P. Liang, "Lost in the middle: How language models use long contexts," Trans. Assoc. Comput. Linguistics, vol. 12, pp. 157–173, 2024, doi: 10.1162/tacl\_a\_00638. \[Online\]. Available: https://aclanthology.org/2024.tacl-1.9/. Accessed: Nov. 24, 2026.

[13\] Anthropic, "Building effective agents," Anthropic Engineering, Dec. 19, 2024. \[Online\]. Available: https://www.anthropic.com/engineering/building-effective-agents. Accessed: Nov. 24, 2026. (Author is shown on the page as Anthropic; individual names not confirmed.)

[14\] J. Hadfield, B. Zhang, K. Lien, F. Scholz, J. Fox, and D. Ford, "How we built our multi-agent research system," Anthropic Engineering, Jun. 13, 2025. \[Online\]. Available: https://www.anthropic.com/engineering/multi-agent-research-system. Accessed: Nov. 24, 2026.

[15\] J. Young, "Effective harnesses for long-running agents," Anthropic Engineering, Nov. 26, 2025. \[Online\]. Available: https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents. Accessed: Nov. 24, 2026.

[16\] P. Rajasekaran, "Harness design for long-running apps," Anthropic Engineering, Mar. 24, 2026. \[Online\]. Available: https://www.anthropic.com/engineering/harness-design-long-running-apps. Accessed: Nov. 24, 2026.

[17\] L. Martin, "Agent harness design: 3 patterns for harnessing Claude's intelligence," Claude Blog, Apr. 2, 2026. \[Online\]. Available: https://claude.com/blog/harnessing-claudes-intelligence. Accessed: Nov. 24, 2026.

[18\] M. Cemri et al., "Why do multi-agent LLM systems fail?" arXiv:2503.13657, Mar. 2025. \[Online\]. Available: https://arxiv.org/abs/2503.13657. Accessed: Nov. 24, 2026.

[19\] S. Peng, E. Kalliamvakou, P. Cihon, and M. Demirer, "The impact of AI on developer productivity: Evidence from GitHub Copilot," arXiv:2302.06590, Feb. 2023. \[Online\]. Available: https://arxiv.org/abs/2302.06590. Accessed: Nov. 24, 2026.

[20\] E. Paradis et al., "How much does AI impact development speed? An enterprise-based randomized controlled trial," arXiv:2410.12944, Oct. 2024. \[Online\]. Available: https://arxiv.org/abs/2410.12944. Accessed: Nov. 24, 2026.

[21\] J. Becker, N. Rush, E. Barnes, and D. Rein, "Measuring the impact of early-2025 AI on experienced open-source developer productivity," arXiv:2507.09089, Jul. 2025. \[Online\]. Available: https://arxiv.org/abs/2507.09089. Accessed: Nov. 24, 2026.

[22\] METR, "We are changing our developer productivity experiment design," METR Blog, Feb. 24, 2026. \[Online\]. Available: https://metr.org/blog/2026-02-24-uplift-update/. Accessed: Nov. 24, 2026.

[23\] DORA, "DORA | State of AI-assisted Software Development 2025," dora.dev, n.d. \[Online\]. Available: https://dora.dev/research/2025/dora-report/. Accessed: Nov. 24, 2026.

[24\] K. Goddard, A. Roudsari, and J. C. Wyatt, "Automation bias: A systematic review of frequency, effect mediators, and mitigators," J. Am. Med. Inform. Assoc., vol. 19, no. 1, pp. 121-127, 2012, doi: 10.1136/amiajnl-2011-000089. \[Online\]. Available: https://doi.org/10.1136/amiajnl-2011-000089. Accessed: Nov. 24, 2026.

[25\] D. Lyell and E. Coiera, "Automation bias and verification complexity: A systematic review," J. Am. Med. Inform. Assoc., vol. 24, no. 2, pp. 423-431, 2017, doi: 10.1093/jamia/ocw105. \[Online\]. Available: https://doi.org/10.1093/jamia/ocw105. Accessed: Nov. 24, 2026.

[26\] Z. Buçinca, M. B. Malaya, and K. Z. Gajos, "To trust or to think: Cognitive forcing functions can reduce overreliance on AI in AI-assisted decision-making," arXiv:2102.09692, Feb. 2021. \[Online\]. Available: https://arxiv.org/abs/2102.09692. Accessed: Nov. 24, 2026.

[27\] T. Gao, H. Yen, J. Yu, and D. Chen, "Enabling large language models to generate text with citations," in Proc. Conf. Empirical Methods Natural Lang. Process. (EMNLP), Singapore, Dec. 2023, pp. 6465-6488, doi: 10.18653/v1/2023.emnlp-main.398. \[Online\]. Available: https://aclanthology.org/2023.emnlp-main.398/ (arXiv:2305.14627). Accessed: Nov. 24, 2026.

[28\] S. Es, J. James, L. Espinosa-Anke, and S. Schockaert, "RAGAs: Automated evaluation of retrieval augmented generation," in Proc. 18th Conf. Eur. Chapter Assoc. Comput. Linguistics: System Demonstrations (EACL), St. Julians, Malta, 2024, pp. 150-158, doi: 10.18653/v1/2024.eacl-demo.16. \[Online\]. Available: https://aclanthology.org/2024.eacl-demo.16/. Accessed: Nov. 24, 2026.

[29\] Y. Zha, Y. Yang, R. Li, and Z. Hu, "AlignScore: Evaluating factual consistency with a unified alignment function," arXiv:2305.16739, May 2023. \[Online\]. Available: https://arxiv.org/abs/2305.16739. Accessed: Nov. 24, 2026.

[30\] S. Machcha, S. Yerra, S. Gupta, A. Sahoo, S. Sultana, H. Yu, and Z. Yao, "Knowing when to abstain: Medical LLMs under clinical uncertainty," in Proc. EACL, 2026, arXiv:2601.12471, Jan. 2026. \[Online\]. Available: https://arxiv.org/abs/2601.12471. Accessed: Nov. 24, 2026.

[31\] K. Singhal et al., "Large language models encode clinical knowledge," Nature, vol. 620, pp. 172-180, 2023, doi: 10.1038/s41586-023-06291-2. \[Online\]. Available: https://doi.org/10.1038/s41586-023-06291-2. Accessed: Nov. 24, 2026.

[32\] A. Stubbs, C. Kotfila, and Ö. Uzuner, "Automated systems for the de-identification of longitudinal clinical narratives: Overview of 2014 i2b2/UTHealth shared task Track 1," J. Biomed. Inform., vol. 58, suppl., pp. S11-S19, 2015, doi: 10.1016/j.jbi.2015.06.007. \[Online\]. Available: https://doi.org/10.1016/j.jbi.2015.06.007. Accessed: Nov. 24, 2026.

[33\] F. Dernoncourt, J. Y. Lee, O. Uzuner, and P. Szolovits, "De-identification of patient notes with recurrent neural networks," J. Am. Med. Inform. Assoc., vol. 24, no. 3, pp. 596-606, 2017, doi: 10.1093/jamia/ocw156. \[Online\]. Available: https://doi.org/10.1093/jamia/ocw156. Accessed: Nov. 24, 2026.

[34\] Microsoft, "Presidio: An open-source framework for detecting, redacting, masking, and anonymizing sensitive data (PII)," GitHub repository, n.d. \[Online\]. Available: https://github.com/microsoft/presidio. Accessed: Nov. 24, 2026.

[35\] M. Kleppmann, A. Wiggins, P. van Hardenberg, and M. McGranaghan, "Local-first software: You own your data, in spite of the cloud," in Proc. ACM SIGPLAN Int. Symp. New Ideas, New Paradigms, and Reflections on Programming and Software (Onward!), Oct. 2019, pp. 154-178, doi: 10.1145/3359591.3359737. \[Online\]. Available: https://www.inkandswitch.com/essay/local-first/ (author copy). Accessed: Nov. 24, 2026.

[36\] M. Dworkin, "Recommendation for block cipher modes of operation: Galois/Counter Mode (GCM) and GMAC," NIST Special Publication 800-38D, Nov. 2007. \[Online\]. Available: https://csrc.nist.gov/pubs/sp/800/38/d/final. Accessed: Nov. 24, 2026.

[37\] RapidAI, "RapidOCR," GitHub repository RapidAI/RapidOCR, README and Apache-2.0 license, n.d. \[Online\]. Available: https://github.com/RapidAI/RapidOCR. Accessed: Nov. 24, 2026.

[38\] P. Lewis, E. Perez, A. Piktus, F. Petroni, V. Karpukhin, N. Goyal, H. Küttler, M. Lewis, W. Yih, T. Rocktäschel, S. Riedel, and D. Kiela, "Retrieval-augmented generation for knowledge-intensive NLP tasks," in Proc. NeurIPS, 2020, arXiv:2005.11401. \[Online\]. Available: https://arxiv.org/abs/2005.11401. Accessed: Nov. 24, 2026.

[39\] Other requirements relating to uses and disclosures of protected health information, 45 C.F.R. § 164.514(b)(2) (de-identification, safe harbor). \[Online\]. Available: https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-C/part-164/subpart-E/section-164.514. Accessed: Nov. 25, 2026.

[40\] HL7 International, "Index," in HL7 FHIR R4 (v4.0.1), 2019. \[Online\]. Available: https://hl7.org/fhir/R4/index.html. Accessed: Nov. 24, 2026.

[41\] HL7 International, "UCUM," in HL7 FHIR R4 (v4.0.1), 2019. \[Online\]. Available: https://hl7.org/fhir/R4/ucum.html. Accessed: Nov. 24, 2026.

[42\] SQLAlchemy Project, "Run multiple Alembic environments from one .ini file," Alembic documentation (cookbook), `docs/build/cookbook.rst`, GitHub repository sqlalchemy/alembic, n.d. \[Online\]. Available: https://github.com/sqlalchemy/alembic/blob/main/docs/build/cookbook.rst. Accessed: Nov. 24, 2026.

[43\] ggml-org, "GGUF," ggml repository, docs/gguf.md, n.d. \[Online\]. Available: https://github.com/ggml-org/ggml/blob/master/docs/gguf.md. Accessed: Nov. 24, 2026. (Read at raw.githubusercontent.com.)

[44\] ggml-org, "quantize," llama.cpp tools/quantize/README.md, GitHub. \[Online\]. Available: https://github.com/ggml-org/llama.cpp/blob/master/tools/quantize/README.md (read at https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/quantize/README.md). Accessed: Nov. 24, 2026.

[45\] Y. Labrak, A. Bazoge, E. Morin, P.-A. Gourraud, M. Rouvier, and R. Dufour, "BioMistral: A collection of open-source pretrained large language models for medical domains," in Findings of the Association for Computational Linguistics: ACL 2024, Bangkok, Thailand, Aug. 2024, pp. 5848-5864. \[Online\]. Available: https://aclanthology.org/2024.findings-acl.348. Accessed: Nov. 24, 2026.

[46\] A. Abouelenin et al., "Phi-4-mini technical report: Compact yet powerful multimodal language models via mixture-of-LoRAs," arXiv:2503.01743, Mar. 2025. \[Online\]. Available: https://arxiv.org/abs/2503.01743. Accessed: Nov. 24, 2026.

[47\] A. Yang et al., "Qwen3 technical report," arXiv:2505.09388, May 2025. \[Online\]. Available: https://arxiv.org/abs/2505.09388. Accessed: Nov. 24, 2026.

[48\] Anthropic, "Donating Agent Skills to the Agentic AI Foundation," Anthropic, Oct. 22, 2026. \[Online\]. Available: https://www.anthropic.com/news/donating-agent-skills-to-the-agentic-ai-foundation. Accessed: Nov. 24, 2026.

[49\] Anthropic, "Create custom subagents," Claude Code Docs. \[Online\]. Available: https://code.claude.com/docs/en/sub-agents. Accessed: Nov. 24, 2026.

[50\] B. Cherny, interview by D. Hu, "Boris Cherny: We cut 80% of Claude Code's prompt," Startup School 2026, Y Combinator Startup Library, 2026. \[Online\]. Available: https://www.ycombinator.com/library/UN-boris-cherny-we-cut-80-of-claude-code-s-prompt. Accessed: Nov. 24, 2026.

[51\] Microsoft, "Retries," Playwright documentation (docs/src/test-retries-js.md), GitHub. \[Online\]. Available: https://raw.githubusercontent.com/microsoft/playwright/main/docs/src/test-retries-js.md. Accessed: Nov. 24, 2026. (playwright.dev did not connect.)

[52\] J. H. Saltzer and M. D. Schroeder, "The protection of information in computer systems," invited paper, 1975 (venue, volume and pages not stated on the opened copy and not yet confirmed). \[Online\]. Available: https://web.mit.edu/saltzer/www/publications/protection/. Accessed: Nov. 24, 2026.

[53\] E. W. Dijkstra, "Notes on structured programming," Technological Univ. Eindhoven, Dept. Math., T.H.-Report 70-WSK-03, 2nd ed., Apr. 1970 (EWD249). \[Online\]. Available: https://www.cs.utexas.edu/\~EWD/ewd02xx/EWD249.PDF. Accessed: Nov. 24, 2026.

[54\] L. Zheng et al., "Judging LLM-as-a-judge with MT-Bench and Chatbot Arena," in Proc. NeurIPS Datasets and Benchmarks Track, 2023, arXiv:2306.05685. \[Online\]. Available: https://arxiv.org/abs/2306.05685. Accessed: Nov. 24, 2026.

[55\] J. Schmidhuber, "Goedel machines: Self-referential universal problem solvers making provably optimal self-improvements," arXiv:cs/0309048, Sep. 2003 (rev. Dec. 2006). \[Online\]. Available: https://arxiv.org/abs/cs/0309048. Accessed: Nov. 24, 2026.

[56\] J. Zhang, S. Hu, C. Lu, R. Lange, and J. Clune, "Darwin Gödel Machine: Open-ended evolution of self-improving agents," arXiv:2505.22954, May 2025. \[Online\]. Available: https://arxiv.org/abs/2505.22954. Accessed: Nov. 24, 2026.

[57\] A. Novikov et al., "AlphaEvolve: A coding agent for scientific and algorithmic discovery," arXiv:2506.13131, Jun. 2025. \[Online\]. Available: https://arxiv.org/abs/2506.13131. Accessed: Nov. 24, 2026.

[58\] ggml-org, "grammars/README.md," in *llama.cpp*, GitHub repository, n.d. \[Online\]. Available: https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md. Accessed: Nov. 24, 2026. (Read at raw.githubusercontent.com.)

[59\] Ollama, "Ollama API reference," GitHub repository, docs/api.md, n.d. \[Online\]. Available: https://github.com/ollama/ollama/blob/main/docs/api.md. Accessed: Nov. 24, 2026. (Read at raw.githubusercontent.com.)

[60\] D. Amodei, C. Olah, J. Steinhardt, P. Christiano, J. Schulman, and D. Mané, "Concrete problems in AI safety," arXiv:1606.06565, Jun. 2016. \[Online\]. Available: https://arxiv.org/abs/1606.06565. Accessed: Nov. 24, 2026.

[61\] General administrative requirements: Definitions, 45 C.F.R. § 160.103 ("Covered entity"). \[Online\]. Available: https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-C/part-160/subpart-A/section-160.103. Accessed: Nov. 25, 2026.

[62\] Health Breach Notification Rule, 16 C.F.R. Part 318. \[Online\]. Available: https://www.ecfr.gov/current/title-16/chapter-I/subchapter-D/part-318. Accessed: Nov. 25, 2026.

[63\] U.S. Food and Drug Administration, "General wellness: Policy for low risk devices," guidance for industry and FDA staff, Jan. 2026. \[Online\]. Available: https://www.fda.gov/regulatory-information/search-fda-guidance-documents/general-wellness-policy-low-risk-devices. Accessed: Nov. 24, 2026.

[64\] U.S. Food and Drug Administration, "Clinical decision support software: Guidance for industry and Food and Drug Administration staff," final guidance, FDA-2017-D-6569, Jan. 2026. \[Online\]. Available: https://www.fda.gov/regulatory-information/search-fda-guidance-documents/clinical-decision-support-software. Accessed: Nov. 24, 2026.

[65\] Apple Inc., "HealthKit," Apple Developer Documentation, n.d. \[Online\]. Available: https://developer.apple.com/documentation/healthkit. Accessed: Nov. 24, 2026.

[66\] Garmin, "fit-javascript-sdk," GitHub repository garmin/fit-javascript-sdk, README, n.d. \[Online\]. Available: https://github.com/garmin/fit-javascript-sdk. Accessed: Nov. 24, 2026.

[67\] N. Carlini, C. Liu, Ú. Erlingsson, J. Kos, and D. Song, "The secret sharer: Evaluating and testing unintended memorization in neural networks," arXiv:1802.08232, 2018. \[Online\]. Available: https://arxiv.org/abs/1802.08232. Accessed: Nov. 24, 2026.
