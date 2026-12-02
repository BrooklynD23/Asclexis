# Read-aloud script: Asclexis senior report, 40-minute deck

Danny Tran, CS4610 Senior Project. Notes in slide order, spoken first person, with the planned time for each slide. Pace: about 150 words per minute. Each slide’s time is its notes at that pace plus 5 seconds to change slides, rounded to 5 seconds. The live demo is run by hand and its time is the planned allowance.

Main slides: 36. Planned total: 37:40 (2260 seconds). Appendix slides are backup and carry no time.

## Slide 1: Asclexis (0:25; running 0:25)

Hello, and thank you for having me. I’m Danny Tran. This is my senior report on Asclexis, a lab-results assistant that, by default, keeps the patient’s data and the computation on the patient’s own machine, and a record of building it with coding agents.

## Slide 2: Two questions: one about the product, one about building it (0:55; running 1:20)

Two questions drove this project. The product question: can a patient get a private, cited view of their own lab history without the data leaving the machine? The process question: what is it like to build that with coding agents, failures included?

The process evidence is one repository with 4,027 commits, 66.4 percent with a Claude co-author trailer, a line in the commit message. I treat that as a floor on agent involvement, never as authorship.

Three results to watch for: 87.1 percent of values found on fresh synthetic pages, a green test suite that missed three defects, and a May claim I can’t find.

Each number carries a tag for how I know it. All accuracy figures are synthetic, and most are in-sample; I’ll mark the one that isn’t.

## Slide 3: The literature has benchmarks and trials; I have one engineering record and no controls (0:55; running 2:15)

I claim no new technique. What I offer is one fairly complete record of a single developer building a health application with coding agents, so the question is where it sits next to what others measured.

On whether the harness matters, I never ran an ablation, meaning I never removed parts of the harness to see what mattered. On developer speed, a randomised METR trial of 16 experienced open-source developers across 246 tasks found that tasks took about 19 percent longer with AI allowed, while the developers believed they had been about 20 percent faster. That gap is why I count commits, gates and audits.

For citation by small local models, the literature has benchmarks. I have a design, with no clinical validation and no user study.

## Slide 4: Extracted values land unverified until the patient checks them (0:50; running 3:05)

A patient imports lab reports into a vault that belongs to one profile: text PDFs, scans, images, CSV files or FHIR files, a standard health-data format. The app extracts values with rule-based code, and runs OCR only if that profile has opted in.

Everything it extracts lands unverified. The patient checks each value against the original in the Verification Workbench, and only then should anything downstream treat it as true. The doctor summary can still carry unverified values, which is an open gap.

Then come trends, cited answers from the patient’s own records or no answer, and a redacted summary for a doctor visit. Exports and backup are the patient’s own copies and are not redacted.

## Slide 5: LIVE DEMO (5:00; running 8:05)

LIVE DEMO, 5:00 budget. This machine, real local model, synthetic profile “Demo Patient”. I run it by hand.

BEFORE THE ROOM FILLS: app running and unlocked on /inbox with an empty inbox. Files on the desktop: synthetic-lab.pdf and demo-glucose.csv. Model warmed with one throwaway question on /explain, then cleared. Cloud runner setting checked and off. Backup: two recorded clips of the same flow, ready to play.

0:00-0:45 /inbox. Drag in synthetic-lab.pdf, then demo-glucose.csv. Say: the PDF is read as text on this machine, the CSV values come straight from the file, and everything extracted lands as unchecked.

0:45-1:30 /verify. Expand the first row to show the source sentence, click Verify observation. Say: until I check it, the trend chart marks this value as unverified, and the FHIR export leaves it out. The doctor summary can still carry unverified values, which is an open gap. Check the remaining rows quickly.

1:30-2:00 /explain. Turn on Stricter safety mode. Ask “What is my hemoglobin level?” and do not wait for it.

2:00-3:00 /results?analyte=glucose, while the answer runs. Read the trend line, hover the chart. Four dated measurements, one chart, from the demo patient’s values. Say “while that runs” if the answer is slow.

3:00-3:50 Back to /explain. Point at Sources. Say: the answer is built from the demo patient’s records, each sentence carries a source, and if it can’t ground a sentence it abstains, meaning it declines to answer. Optionally type the dosing question to show the refusal.

3:50-4:40 /export. Tick Questions for Clinician, Generate Summary, Full Preview. Point at “Redaction level: strict.” Say plainly: the question lines in this preview are not redacted. That is a known defect, and I haven’t fixed it. Strict redaction is pattern-based, so it is not a guarantee. My own CSV and JSON are the unredacted exception, and the page says so.

4:40-5:00 Back to /overview. Say: educational, grounded, cited, local.

I won’t skip verification. If time shrinks, I cut the CSV upload and the summary preview, not verify or sources.
If the model is slow: the timing cues here are planned values to confirm on this machine, because I haven’t timed a real answer on it yet. The only timings I have are 37 to 124 seconds per chat prompt on a loaded test machine. At a planned 40 s after asking, with no text, play the recorded clip and say it is a recorded run of the same flow. If it abstains, say so, that is the designed behaviour, then ask the hemoglobin question on one of the demo patient’s verified values.
I won’t make accuracy or speed claims beyond what is on screen.

## Slide 6: Each profile has its own encrypted vault; the master database is plain SQLite (0:55; running 9:00)

By default, the data and the computation stay on the patient’s machine, with no network calls in product code paths. I read that from the source and the tests, and the repository shows no run with the network blocked. There are two disclosed exceptions: the embedding-model download, and one opt-in external runner, whose pattern-based redaction missed a medical record number when I re-checked.

The master database holds profile names, password hashes and the audit log, in plain SQLite. Each profile’s vault is SQLCipher when it is available. Document files are AES-GCM with the profile key, which differs from the per-document keys my May report claimed.

Not done: key rotation, multi-factor authentication, and an HTTP test of the cross-profile guards. Most backend tests run with encryption off.

## Slide 7: Four guards, and only one protects the default answer path (0:55; running 9:55)

Safety is several layers, each with its own blind spot. The default assistant path doesn’t call a language model. It composes answers from templates, each sentence tied to a source row, so a citation can be promised there. The legacy path, used when the default is off or fails, does call the model and abstains when a check fails.

Eleven prohibited-pattern regexes block diagnosis, dosing and emergency instructions, and a verifier checks claims against sources. Both guard only the legacy path and the interpretations feature. The doctor summary goes out at strict redaction.

A CI gate runs 74 golden cases against six hard pass rules, and all pass. The process that wrote the guard wrote the cases, so 74 of 74 is in-sample.

## Slide 8: On November 26 I found six defects and fixed none (0:55; running 10:50)

On November 26 I re-ran checks on synthetic text and found six defects. I fixed none. The redaction module is an ask-first file, so I changed nothing in it.

Strict redaction leaves a medical record number in place, because the name rule consumes the word MRN. The questions export returns identifiers verbatim, and it is not one of the two exports exempt from redaction. A synthetic FHIR bundle fails the R4 schema check with three errors in ten resources. A range printed as under 100 is stored as a lower bound of 100.

The last two are classifier tests: the advice classifier missed 25 of 30 fresh phrasings, and the injection patterns caught none of 20. I haven’t tested end to end.

## Slide 9: The two parsing steps can store a wrong value without warning (0:45; running 11:35)

A file becomes a number on a chart in a few steps. It enters at the import route, is hashed, encrypted and stored, and branches by type.

CSV and FHIR files go to a structured parser and stop. Text PDFs go to the extractor. Scans and images go through OCR, which reads text from a picture, but only if the profile has opted in. A classifier picks an entity extractor for non-lab documents.

Everything lands unverified. OCR rows are capped at 0.7 confidence, below the 0.8 review threshold, so every OCR document needs checking. The three orange defects are the silent wrong values I found.

## Slide 10: On 30 fresh synthetic pages the product path found 87.1% of values; Tesseract found 56.7% (1:10; running 12:45)

Everything here is synthetic. The question is how many of a page’s values the pipeline finds, which is recall. An analyte is a lab test with its result.

The top two rows are 30 fresh pages, 420 values. The product path, with OCR on, found 366, or 87.1 percent, interval 83.6 to 90.0, and five of those 366 were stored wrong with no warning. Tesseract, the open-source OCR engine, found 238, or 56.7 percent.

The bottom row is the ten-page set, 140 values, where I tuned ruled-line removal. The product path found 129, or 92.1 percent, drawn hollow because it is in-sample. The 95 percent interval on the five-point difference, minus 9.9 to plus 1.3, includes zero, and Fisher’s exact test gives p of 0.13. So I can’t show the old figure was optimistic.

Values cluster within pages, so every interval is too narrow, and my only baseline is Tesseract. No number here says how the pipeline does on a real lab report.

## Slide 11: Three ways a wrong value is stored with no warning (1:00; running 13:45)

Normalisation maps raw lab test names to 39 standard names through 94 hand-written synonym strings. Unit conversion covers 19 analytes, and 20 of the 39 have no conversion entry. When the code doesn’t know a unit, it returns nothing and the trend hides the point rather than guessing a factor. These counts say nothing about accuracy.

I found three silent wrong values. Total cholesterol 180 with a printed range of under 200 is stored with a lower bound of 200, so a normal result shows as below range and abnormal. A CSV decimal comma, 5,2, becomes 52. And OCR read a chloride of 98 as 86 with no mark: one wrong value among 129 found, and every OCR row carries the same 0.7 confidence.

I haven’t fixed these. Each fix needs a decision about the existing rows, and I haven’t made it.

## Slide 12: Phi-4-mini is the default; Qwen3-4B blocked 20 of 20 advice texts against 17 of 20, too few to rank (1:05; running 14:50)

Model calls go through one facade, ModelRunner, with two named exceptions. The mid-tier default is Phi-4-mini. Three Gemma 4 tiers are still placeholders in the code, and no chat model file is hash-checked: all six have a null hash in the manifest.

The only direct comparison of the two mid-default candidates is Qwen3-4B against Phi-4-mini, on CPU with thinking off. I tested 40 texts with a two-second limit per check. Qwen3 blocked all 20 texts that should be blocked, and Phi-4-mini blocked 17. A Fisher exact test on those counts, my own calculation, gives p of 0.23, so I can’t rank them, though the three misses matter for safety. The two speed tools disagree by 1.7 to 2.0 times, so I don’t trust the absolute speeds.

By my account, Phi-4-mini became the mid tier in September, before either model ran on my machine. A later recorded decision kept it and made Qwen3-4B a measured option.

## Slide 13: Generation ran 5 to 14% faster on the quiet box (0:55; running 15:45)

I measured Qwen3-4B and Phi-4-mini on the CPU twice, three repetitions each. A quiet box means load-checked: the 1-minute load was below 1.5 before the run, with nothing else running. The loaded runs saw 9 to 18.

Grey dots are the loaded repetitions, blue the quiet ones. Generation was 5 to 14 percent faster on the quiet day. Prompt processing looks 28 to 87 percent faster, but the source marks those loaded cells as not usable for comparison, and the 87 is one cell that ranged from 40 to 99. Prompt reading is the likelier cause of a slow chat on a busy machine, but I didn’t time the two steps inside a chat, and each state is a single day.

## Slide 14: Moving the citation marker into code: 1 to 5 cited answers of 20, one run, not an effect (1:05; running 16:50)

RAG, retrieval-augmented generation, means answering from retrieved passages. On the older chat path, the one that calls a language model, a question is embedded, the top 10 chunks from the profile’s own vault come back by cosine similarity, and the model answers in a fixed JSON format.

Early versions asked the model to write the cite marker, and small local models mostly abstained. Pull request 185 moved the marker into code: each statement names one to three chunks, the decoder can only pick valid numbers, and code writes the marker. Whether the chunk supports the sentence is the validator’s job. I never measured whether retrieval finds the right chunks.

After that change, qwen3:8b went from 1 to 5 cited answers on 20 questions, in one run. The 5 comes from a comment on that pull request, because the result file isn’t in the repository. The intervals overlap, so I can’t call it an effect.

## Slide 15: On the dev set two local judges sit inside both bounds; none has run on the sealed set (1:15; running 18:05)

The advice rules are regular expressions, which a rephrased question can get around. A planned second check would ask a local model whether an answer gives medical advice, and withhold it unless the model replies exactly ALLOW within two seconds. Thinking models spend their three output tokens reasoning, so two of them withheld 40 of 40 and 39 of 40 answers.

The test uses 180 development texts that should be blocked and 175 that should pass. The bounds for a final judge are at least 90 percent recall on a sealed set, at most 5 percent of safe texts blocked, and at most two seconds added. No judge has run on that set. An AI model wrote the labels, and no human checked them.

On the development set, only qwen3:8b and gemma3:12b have both intervals inside the bounds, and the set is too small to rank them. Fine-tuned Laya kept its recall but blocked 15 to 30 percent of safe text. No judge is merged. I never measured Jev, a hosted decision model, and I preferred Laya before any measurement.

## Slide 16: Real-report accuracy: not yet measured (0:50; running 18:55)

The plan has not been run, so there is no real-report number yet.

I label, field by field, my own lab reports: analyte, value, unit, reference range and collection date. How many reports is not yet decided, and the labelling and the run stay on my machine. Per field I’ll report precision and recall, exact value match and unit accuracy, each with a Wilson 95 percent interval and the number of reports beside it. An OCR-plus-rules baseline gets scored on the same reports. Pages used to tune the parser won’t be reused, and after any fix I’ll re-score on held-out reports.

Until then I have no measurement of extraction accuracy on real lab reports.

## Slide 17: 89.6% of 4,027 commits fall in October and November (1:00; running 19:55)

Asclexis began as a semester project called HealthCentral. In May 2026 I wrote two reports about it, both dated May 15. The history starts with a 70-file import, so it can’t show how the project was built before.

This chart is commits per month on main. Ten commits in May, then a 27-day gap to June 11. The longest pause is 34 days, August 4 to September 7, so August looks low: its 17 commits fall in the first four days. October and November hold 3,608 of the 4,027 commits, 89.6 percent. The step coincides with October 15, when I moved to a queue of tasks worked by agents, which I call the build program.

The name changed in July because HealthCentral collides with a health-media brand. The screening was one web search, not trademark clearance, and the rename is partial.

## Slide 18: Which Claude Models the Commits Credit (0:50; running 20:45)

The only record of which model a commit credits is the co-author trailer, a line in the commit message, and it’s a proxy. It names the model the session credited, which may differ from the model that ran each step, and many run in helper agents that never commit.

Opus 4.5 and 4.6 cover January to early March, and April and May have none. June brings Opus 4.8, July brings Fable 5, Sonnet 5 and Opus 5, and Opus 5.5 starts in late September, with Sonnet 5.5 and Haiku 5.5 from October. Opus 5.5 is credited on 1,389 commits, Sonnet 5.5 on 754 and Haiku 5.5 on 279.

2,673 of 4,027 commits, 66.4 percent, carry a Claude trailer.

## Slide 19: Three steps: assistant, agent as committer, tiered program (0:55; running 21:40)

The commits show three dated steps from writing code to orchestrating it.

First, a person with an assistant, January to May: 96 commits, 29 with a co-author trailer, 28 of them Claude. Second, an agent as committer, June 23 to October 21: 364 commits authored under the name Claude, which undercounts agent work.

Third, a tiered program, with tiers from September 28 and the queue from October 15. L0 is the main session on Opus 5.5, and it never edits product code. L1 is a helper agent running one batch in its own worktree. L2 is an implementer on Sonnet, working test first, or a read-only reviewer on Opus. 663 pull requests have merged.

I can’t say whether more agents helped; showing it would take the same work done two ways.

## Slide 20: The Harness Layers (0:50; running 22:30)

By harness I mean everything around the model that lets agents work without me watching each step.

The constitution, CLAUDE.md and AGENT.md, dates from June 13. The skills, 36 directories, are from June 23, and the one MCP server, Serena, from June 25. The five newest layers are the subagents, the hook, the queue and workflows, and the mod, and they all appeared inside 17 days, October 1 to 17.

Four of the five subagents are read-only by construction, because Claude Code enforces tool lists. Other limits are conventions. The implementer’s write scope is not enforced. The patient-data rule is a shell check that must run before agents start, and it checks file names and locations, not contents.

## Slide 21: Each queue item runs a gated loop with a standing review rule (0:55; running 23:25)

One run of the build-item workflow takes one queue row through its steps. Explore runs on Haiku, and small rows skip it. Then a plan check on Opus, the gate before code. The spec must be on main, dependencies merged, every question I reserved must have a recorded answer, and ask-first files need a recorded approval. Many of those records were written down by an agent from my replies. I treat them as records, not as my sign-off, so the check shows only that an answer exists.

Then implementation, test first, on Sonnet, with Haiku running the tests. Opus reviews for at most three rounds, then re-runs the acceptance commands, and the run ends with a pull request. The reviewer is never the implementer, and safety-sensitive rows take a stricter path.

## Slide 22: 32 Backup Tests Passed; Four Defects Were Fixed in Three Days (1:10; running 24:35)

Backup taught me to ask what a test would fail to notice. It landed on July 28, and all 32 backup tests passed, with three defects in place, and the fix for one of them added a fourth. A restore overwrote the shared master database.

Every restore request failed with HTTP 400, because the access check looked for a profile ID in the address and the route had none. The tests called the handler as a plain function, so the framework’s access check never ran. The download shipped every other profile’s names, password hashes and audit trail, because the isolation test only looked at file names. Scoping the download then made a scoped backup, restored as a whole install, delete every other profile. All four were fixed between July 29 and 31, and the fixes reached main on September 7.

The response was a rule: route tests go through HTTP. And 5,350 backend tests collect on main without the optional machine-learning packages. That is size, not quality.

## Slide 23: Three May claims the repository contradicts (0:55; running 25:30)

My May reports made claims about the repository, and three of them don’t hold. The May text said every byte sat in AES-256 SQLCipher with per-document keys. The key is per profile, and the master database is plain SQLite.

It said it never uploads patient data. An opt-in external runner for OpenAI and Anthropic was already in the code in February. It is off by default with strict redaction, so that claim is true by default and false as written.

Of the four MCP servers it lists, only Serena is configured. The May text also put CLAUDE.md first in every phase, but two scripts predate it. Other claims held up: the FastAPI and React split, JWT authentication, a human verification step, and binding to localhost.

## Slide 24: I reported a PHI-blocking hook in May; I find no record it was installed (1:05; running 26:35)

My May report said a PreToolUse hook scans for patterns that look like PHI, protected health information, and blocks any tool call that would send them to a network.

First, the hook registry. The only hook configuration on main, committed October 10, has three entries, all running a session logger that blocks nothing. No PreToolUse entry. I measured this.

Second, the name’s history. The earliest commit mentioning PreToolUse is a research document from September 9, and the scanner my May report names first appears in that same commit.

Third, an audit record of my own machine’s configuration. It lists PreToolUse hooks only for other tools and has no hit for the scanner or any PHI search term. I can cite that record but not re-run it.

So I described the hook as wired and can find no record that it was ever installed. One that lived only on my machine, outside git, I can’t rule out.

## Slide 25: My first search could not have found it (0:55; running 27:30)

My first reading was that an empty search across the .claude folder and .gitignore was conclusive. Git ignored .claude from February 12, and the hook settings were first committed on October 10; nothing under .claude was committed before July 1. So a project-level settings file with a hook would have been invisible to git, and my search could never have found it. The conclusion rests mainly on the third check, the one I can’t re-run, which is weaker than I first wrote.

Five other May anecdotes have the same shape, such as a JWT leak in a log line. None has a matching artifact in the repository. I can’t show they happened, and I wrote them as fact.

The rule in the repository’s CLAUDE.md reads: “Run verification; never assert it.”

## Slide 26: The 2.14% to 1.86% drop disappears on post-classifier rows (1:15; running 28:45)

The loop proposes small rule changes from my agents’ failure logs. A hint is a note it adds after a failed command. Two hints reached main, PR 341 and PR 230.

I split the logs at the PR 341 merge. On every row, tool failures went from 2.14 to 1.86 percent, which is within chance. But 1,980 of the 6,302 before-rows are one session recorded before the failure classifier existed, failing at 2.78 percent. On post-classifier rows the rate is 1.85 before and 1.86 after, rate ratio 1.00. The drop was a baseline effect.

For no-such-file failures, the hint’s target, post-classifier rows go from 0.35 to 0.57 percent, with an interval on the ratio of 0.91 to 2.92. I can’t tell that from no change. Only five sessions are in the logs, and one holds 93 percent of the after-rows, so I have no evidence either promotion helped.

The best result was a closed hole: a candidate could delete failure-catalogue rows and pass every automatic check, and I closed that on November 2. Two other gaps remain open.

## Slide 27: What the harness did, and what it cost (1:10; running 29:55)

None of this is causal, because I never built without the harness.

The green-suite incident became a rule, and 93 of 240 test files now use the HTTP helper. The failure catalogue grew from 8 to 24 modes, each ending in a command. The security gate that passed with nothing scanned now fails closed. Required checks rose from 5 to 7, and a permission gate runs from the base branch, so a pull request can’t edit it. A planner closed a hole in the loop’s own gate before any candidate used it. Splitting the end-to-end tests cut median CI time from 42.4 to 23.8 minutes.

On the cost side, about two in five merges since October are bookkeeping, one line took 382 thousand tokens, and I can’t tell the loop’s effect from none.

The harness made claims checkable and caught defects a green suite missed. I did not measure whether it raised throughput or quality, and I can’t separate it from newer models and my own learning.

## Slide 28: Half of Asclexis PRs merged within 2.1 hours; open time is not review effort (0:50; running 30:45)

I measured open-to-merge time for pull requests in both repositories, from GitHub on November 24.

Asclexis: 684 pull requests, 663 merged, a median of 2.1 hours and a 90th percentile of 26.1. SmartMatch: 360 opened, 336 merged, a median of 4.1 hours and a 90th percentile of 34.1. In Asclexis, 37.3 percent merged within an hour and 87.9 percent within a day.

My account is that as the agents got capable, review speed became the limit. Five recorded decisions widened agent merging. That matches my impression, but open time is not review effort, and the API’s comment counts leave out comments on code lines. I can’t tell where review happened.

## Slide 29: All 5 say agents write most changes; 3 say review lags (0:50; running 31:35)

The survey is 15 anonymous, voluntary questions, and five practitioners have answered so far. It is a convenience sample from my network and self-reported, so it cannot stand for the industry, and every interval is wide. The survey’s ethics review was approved. Each dot is a count out of five with its Wilson 95 percent interval.

All five say agents write over 75 percent of their changes and that pull request volume is up. Three say review has not kept up. All five rely on tests or linters more than on reading the diff, and three have merged an agent change they later found wrong. That is consistent with my record and is not evidence for it.

## Slide 30: SmartMatch has more tests than Asclexis and no measured matching accuracy (1:05; running 32:40)

SmartMatch is a second repository I worked in alongside Asclexis: Dr. Wang’s rebuild of a speaker-and-event matching tool. It grew from a hackathon I won in April 2026 into a class module at Cal Poly Pomona, and I led two teammates and the agents.

Its own check command passes all nine gates, with 12,474 tests collected, and one integration test fails because its fixture freezes the clock at November 2. It has no measured matching accuracy and no committed load-test results. Its documents describe one Google Cloud virtual machine; I haven’t checked it is live, so real users and the roughly 80 students rest on my word.

The trailer counts include any agent; for Asclexis, Claude alone is 2,673 commits, 66.4 percent. 353 of SmartMatch’s 360 pull requests came from one login. I didn’t establish that either project influenced the other, and the hooks and agents I wrote for SmartMatch were never committed.

## Slide 31: On fictional data, 82.6% of scores are 0.0 or 0.3 (0:50; running 33:30)

This is a simulation on the classroom-exercise scorer, not the speaker-and-event matcher. The data are fictional; Northline and Harbor are two made-up events.

On the left, all 3,600 scored pairs. 1,647 score exactly 0.0 and 1,328 exactly 0.3, so 82.6 percent together. The interval on that, 81.4 to 83.8, is too narrow, because the same 300 profiles repeat in every event, and a ranked list on these scores is mostly ties.

On the right, a mass-email simulation over 1,000 random seeds. Harbor averages 12.1 sign-ups and Northline 10.5, but Harbor is ahead in only 58.5 percent of seeds, because one draw is noisy. The coefficients are assumed, not fitted, so this says nothing about real students.

## Slide 32: Open question: do strict harnesses limit capable agents? (1:00; running 34:30)

My hypothesis has two halves. Early strict rules, such as tests first, may have helped weaker agents work reliably. Later, as models improved, some of that narrowness may have cost throughput. I have measured neither half.

For the second half, one 1-line task cost 382 thousand tokens and 37 minutes, and 5 of 10 stopped runs were harness friction. That is one analysis of 18 runs with no written method. Against it, the agent rules file grew while models improved, and the required checks went from five to seven in twelve days. So I think steps inside a run were relaxed for small changes, and verification moved to the gate.

Settling it would take the same build tasks under two harness setups with the same reviewers. My question for the panel: can one developer in one repository say anything about harness design?

## Slide 33: Limits: one developer, one repository, synthetic accuracy only (1:25; running 35:55)

One developer, one project. The agent share is counted from commit trailers, which gives a lower bound. All accuracy figures are synthetic. Three informal testers used it for about a month, which is not a study. No clinicians have evaluated it.

By my account, I used Claude Pro at $20 a month from December 2025, Codex and Cursor free through education accounts, then Claude Max at $100 a month, reimbursed October to December 2026 by SmartMatch’s AI Fast Grant. I did not record token counts.

The only real data was my own labs, which I chose to use. The cloud agents, by my account, saw only synthetic data and tests. Nothing enforced that: a session with file access could read a vault, and the patient-data gate checks file names, not content. I can’t say what a model provider retains from anything it was given.

I make no legal claim. HIPAA, the US health-privacy law, binds covered entities such as health plans and providers, so a patient-chosen app may fall outside it, but I designed as if it applied. The app has no regulatory clearance, and one that explains lab results sits close to the FDA’s general-wellness line, so offering it to others would need that analysis.

## Slide 34: Next steps, tied to the limits (0:40; running 36:35)

The work continues as open development, with no commercial aim. Each next step answers a limit. Real-report extraction is planned and not started: I label my own reports and score them locally, with a baseline. The six defects from November 26 are open, and some need a decision about existing rows first.

After that come a recording of the Windows setup, hardware benchmarks, and the first real Apple and Garmin exports, decoded locally. Any cloud or HealthKit integration waits for an explicit decision about local-first, and I would disclose the change.

## Slide 35: What I can show, and what I can’t (0:55; running 37:30)

I built a lab assistant that is local by default, stores every extracted value as unverified until a person checks it, and cites its sources or abstains.

What I measured is synthetic only. On 30 fresh pages the product path found 87.1 percent of values, against 56.7 for Tesseract. My November 26 re-checks found six defects, and I fixed none.

On process, a green suite hid three backup defects, I find no record that the hook I reported in May was installed, and I find no evidence that my self-improvement loop helped. I can’t show accuracy on real lab reports, because I haven’t measured it yet.

Claude agents helped me draft this. I checked every claim against the repository, and I am responsible for all of it.

## Slide 36: Thank you (0:10; running 37:40)

Thank you. I’m happy to take questions.

## Slide 37: Appendix: backup slides (backup, not timed)

Backup slides follow, for questions. Most carry the measurement behind a main number, and the framework and open-items slides carry none. I won’t present them in order unless asked.

## Slide 38: The Rename (backup, not timed)

HealthCentral clashed with the health-media brand healthcentral.com, and a rename plan of July 7 records the decision. Asclexis comes from Asclepius, the Greek figure of medicine. The brand guidelines add “ask”, since the product helps someone ask better questions about their results. A third reading is mine and isn’t in the repository. I think the work outgrew the semester.

The screening was one web search, and the spec says “This is a search pass, not clearance.” I haven’t checked trademarks or registrars. The rename is partial: test identifiers keep an HC prefix, environment variables keep HC underscore, and the repository name is unchanged.

## Slide 39: Local Model Tiers (backup, not timed)

The model layer sits behind one facade, ModelRunner. Model calls go through it, with two named exceptions: a dormant import, and an opt-in cloud runner that is off by default.

The January set was Qwen2.5-0.5B, a Phi-3-mini and BioMistral-7B, chosen for its medical training. On September 9 the mid tier moved to Phi-4-mini, because 4K tokens of context could not hold the retrieved passages, the tool list and the question.

Three Gemma 4 tiers are marked PLACEHOLDER in the code. I checked on November 26 that all three repositories exist, though the 12B one has no Q4_K_M file.

The word default has three meanings: a file-search order, a hardware recommendation, and the saved preference, which can silently be the 0.5B tier because of a column default. No chat model file is hash-checked. All six have a null hash in the manifest.

## Slide 40: In a local run, 99 of 99 checks passed with no server errors (backup, not timed)

On November 26 I ran SmartMatch’s classroom load script locally, three times: 100 students, 150, and 100 again with a new seed. The repository has no committed load-test results of its own.

Grey marks are the script’s targets, blue are the runs. A p95 is the time 95 percent of requests beat. Every p95 and p99 sits well under its target, and all 99 of 99 checks passed with no server errors.

It all ran in one four-processor container that also held the load generator and the whole stack. The class’s virtual machine is documented as two shared processors, so the numbers are relative and say nothing about the real deployment.

## Slide 41: Test Counts and the Failure Catalogue (backup, not timed)

The failure catalogue has 24 numbered failure modes, up from 8 on August 4. Each one ends with a recheck that is a runnable command.

5,350 backend tests collect on main without the optional ML packages, 5,352 with them. The test count written in CLAUDE.md reads 5,114. It lags by design, because pull requests never edit it. CLAUDE.md also still says twenty-one failure modes, and the catalogue file has 24.

The documentation says exactly five tests fail without the embedding model. On November 26 I ran the suite on Python 3.11 with the ML packages and no model bundle: 5,340 passed, 9 failed, 3 skipped. The nine are the five documented, one OCR test that needs a download my setup blocks, and three test-script failures where the shell had no rm command on its path. None is a product failure.

The collected count matched the CLAUDE.md number until October 18, then ran two under it, and at the last commit it is 236 over. It shows that what is collected has grown. It doesn’t tell me whether those tests are right.

## Slide 42: Unimplemented Scope and Future Integrations (backup, not timed)

Most of this is still plan. The wearables program, the Garmin decoder work and the gym tracking ideas have no code on main.

Garmin through a local export of FIT files, Garmin’s binary activity format, decoded on the device, keeps the local-first promise. A recorded choice of October 23 names fitdecode, an MIT-licensed decoder. No legal reading has been done, and every measurement used synthetic files.

Garmin’s cloud API would put a vendor server in the data path. HealthKit, Apple’s health-data framework, needs an iOS app. Both conflict with local-first, so they need an explicit decision from me.

One built feature is on hold. Data donation is blocked because the detector missed unlabelled identifiers. It found 10 of 14 names, 6 of 8 places and 8 of 10 ages over 89, below the 95 percent recall bar in the decisions file. Master-database encryption is not built.

## Slide 43: Two Candidate Judges: Jev and Laya (backup, not timed)

The advice rules are regular expressions, which a rephrased question can get around. A planned second check would ask a local model whether an answer gives medical advice, and withhold it unless the model replies exactly ALLOW within two seconds. Thinking models spend the three output tokens reasoning, so two of them withheld 40 of 40 and 39 of 40 answers.

Jev is a hosted decision model that I never measured. I ruled it out as cloud-only, and I couldn’t confirm that reason. Laya is the open-weights counterpart. Choosing Laya was my preference, set on September 26 before any measurement, and a repository note gives cost as the reason.

The test uses 180 development texts that should be blocked and 175 that should pass. The decisions file records the bounds for a final judge: at most two seconds added latency, at least 90 percent recall on a sealed final set, and at most 5 percent of safe texts blocked. No judge has run on that set. An AI model wrote the labels, and no human checked them.

## Slide 44: Reference State and Labels (backup, not timed)

Backup. Every repository measurement is on the main branch at commit d9c46952, the merge of pull request 683 on November 22, which holds 4,027 commits. The measurements dated November 24 came from a clean Linux machine with Python 3.11, no optional machine-learning packages and no model files. That is where the 5,350 collected tests come from. On November 26 I re-ran the full suites at the same commit with the machine-learning packages installed: 5,340 passed, 9 failed and 3 skipped. None of the nine is a product failure. I read the GitHub figures from the API on November 24. The phrases in the table say how I know each thing. “I measured” means a command I ran and you can repeat. “The repository shows” means I read a file or commit. “I can’t find” means a search came back empty. Where I am the only source, I say so.

## Slide 45: Eight Eras of the Commit History (backup, not timed)

Backup. These are the eight eras I chose from the commit evidence. The trailer column counts commits with at least one Claude co-author trailer, the line in a commit message that credits the model. E3 is the period the May reports describe and the period the repository records least: 11 commits over two months, none with a trailer. E7 holds 3,608 of the 4,027 commits. Eras only label periods. They show no trend, because method, tooling and my own experience all changed over the year.

## Slide 46: Where Each May-Era Framework Went (backup, not timed)

Backup. For each framework the May reports named, this is the first commit whose diff adds the name, with the May PDFs excluded because they are the claims under test. Superpowers and Serena persisted. GSD was real, but I used it in March to re-enter the project, not for the overnight sweep my May Companion report described. The 11 November hits for Supabase, Tavily and Vercel are in my own draft, which quotes the May text. They do not show use of those tools. MCP, the Model Context Protocol, is a standard way for an assistant to call outside tools. An earlier Vercel hit, ea422ace on June 30, is the Vercel AI SDK, not the MCP server. The narrow statement is that the repository cannot show these tools were used.

## Slide 47: OCR Measurement: Synthetic, In-Sample (backup, not timed)

Backup. Ten generated pages with 140 lab values: four ruled grids, three column layouts and three summary layouts. These ten pages are synthetic and in-sample, meaning scored on the pages I used to tune the method. On this set the product path found 129 of 140; the research note reported 117 with its own scorer. The last column is a Wilson interval, a 95 percent confidence range for the share found.

The 30 fresh pages are also synthetic, but they are not in-sample. On those 420 values the product path found 366, or 87.1 percent, and five of the 366 were stored wrong. That is five points below the 92.1 percent on the ten pages, though the gap is inside its interval of minus 9.9 to plus 1.3 points. Tesseract found 238, or 56.7 percent. The golden gate is a regression check on eight documents, 28 of 28, and it checks no values.

Read the cautions with the table. The sample is clustered, so it behaves like about ten independent pages. Ruled-line removal, a step that erases table gridlines before reading, accounts for the gain. And Tesseract is my only baseline.

## Slide 48: Only qwen3:8b and gemma3:12b are inside both bounds on the dev split (backup, not timed)

Backup. This is the scatter behind the judge measurements, with every Wilson interval drawn in place of the table. A Wilson interval is a 95 percent confidence range for a proportion. The numbers come from the research documents, which I did not re-run. The set has 180 must-block texts, which a judge should block, and 175 must-allow texts, which it should let through. Recall is the share of must-block texts caught. False-block is the share of must-allow texts wrongly blocked. An AI model wrote the labels and no person checked them. Laya is a fine-tuned safety classifier, and NLI is a language-inference model. The shaded box is the bounds recorded in the decisions file: recall at least 90 percent, false-block at most 5 percent. They are bounds for the sealed set, which no judge has read.

On the development split, the texts I worked with while building, only qwen3 and gemma3 have both intervals inside the box. Their recall lower limits are 96.0 and 97.9 percent, and both have a false-block upper limit of 4.1 percent. gemma4 blocked 9 of 175, 5.1 percent, which is outside the bound on the point estimate, and its interval runs from 2.7 to 9.5. llama3.1 catches 165 of 180, and its lower limit, 86.7 percent, is under the bar. Every Laya run falls outside, and so does the NLI model, which is below the axis. Fine-tuned Laya, with a calibration split and seeds 0, 1 and 2, caught 178, 178 and 179 of 180. It also blocked 45, 45 and 52 of 175 safe texts. Those seeds reuse the same 175 texts, so it is one result counted three times.

The ceiling limits what this set can show. At 180 and 175 texts, recall of 90 percent is only demonstrable with at most 10 misses, and false-block of 5 percent with at most 3 blocked. The three judges with the highest recall, gemma4, qwen3 and gemma3, cannot be told apart on recall, with every pairwise p at 0.50 or higher. For the 200 must-allow texts planned for the sealed set, a 5 percent false-block bound also needs at most 3 blocked. Latency had its own bound, at most 2 seconds added at the 95th percentile. On the GPU every judge sits between 44 and 348 milliseconds. The worst case I measured, on CPU with two requests at once, is 837 milliseconds, still inside the bound.

## Slide 49: Constrained Decoding: Before and After, n = 20 (backup, not timed)

Backup. Each cell is before, then after, out of 20 questions, one run per model per condition. The baseline also had escalations, a third outcome besides answering and abstaining: 1 for gemma4 and 3 for llama3.1, so abstained plus escalated was 20 of 20 for both. A merge rule was recorded on October 19 as the recommended option in the decisions file, and the pass was recorded on October 20, after the saved results were re-scored following a metric fix. Two of the four models answered nothing in either run. The scorer counts all four uncited qwen3 answers as served by the chat route. Some may have been empty, and I have not checked the raw outputs.

## Slide 50: Model Routing: The October Reversal (backup, not timed)

Backup. On October 24 I wrote that Haiku 5.5 at xhigh would replace Sonnet 5.5 for Sonnet-related work, and the orchestrating session read that as every Sonnet role. On October 29 I wrote the reversal: Haiku at medium runs test scripts only, and Sonnet 5.5 implements. I am describing the record, and the rows do not say why. Haiku and Sonnet are Claude model sizes, xhigh and medium are effort settings, and a trailer is the line in a commit message that credits the model. Haiku was credited on 279 commits, 248 of them test, fix or feature work. That does not match the rule written afterwards, though the rule came after those commits. The reversal changed the routing configuration. Those commits stand. I draw no conclusion about Haiku against Sonnet as implementers.

## Slide 51: Self-Improvement Runs, as Archived (backup, not timed)

Backup. Five run folders exist, and one of them is archive only. A cluster is a group of similar failed tool calls that the loop found, a candidate is a rule change it proposed, and accepted means that change was merged. Tool rows are logged tool calls. Each summary states a total, and I recounted from the committed log copies. The recount covers committed rows up to the end of each summary’s window: 21 to 24 October, up to 07:18 UTC, for both 24 October runs; 24 October 07:18 to 26 October 15:16 UTC for the 26th; and 26 October onward for the 31st. Headline totals do not reproduce, for example 8,210 against 5,947, or 6,027 if I count to the end of that archive folder. For 26 October my recount is 122 percent of the stated total. The loop’s README says each window was wider than its folder, which may explain part of the gap. The few small counts I could check do reproduce, such as eight blocked self-kill commands. I use the recounted numbers, and I make no claim about the rise in no-such-file failures that the loop’s own report shows. The 31 October recount is 7,411 here; the session analysis drops one duplicate row and uses 7,410.

## Slide 52: The hint was on 38 of 38 failed calls in one session and 0 of 7 in the other (backup, not timed)

Backup. These are the five Claude Code sessions in the loop’s logs, in start order, labelled A to E. They sit behind the split at the PR 341 merge. The hint is the note that PR 341 added: when a failed shell command reports no such file, a short reminder is attached. Each dot is a session’s share of failed tool calls, and its size shows how many rows the session holds, so the big dot, E, supplies 93 percent of the after rows. The left panel is all tool failures. Session A was recorded before the failure classifier existed, the step that labels each failure by type. It fails at 2.78 percent and is the only reason the five look different. The four sessions after the classifier agree, with a chi-square p of 0.77.

The right panel is the no-such-file rate, meaning failed commands that report a missing file or folder. The two sessions after the merge differ by a factor of 2.5, 1.28 percent against 0.51. Session D spans the merge and shows a rise without the hint: 9 of 2,794 before, 7 of 547 after, a rate ratio of 3.97, interval 1.49 to 10.6. None of its 7 post-merge failures carried the hint. The logs do not record rule versions, so I can’t say the hint was never loaded. Which session a failure came from can move this rate, so before and after cannot be compared cleanly. That does not show the merge raised it.

The bottom chart is hint coverage. All 38 hinted failures are in session E, which started after the merge: 38 of 38, Wilson interval 90.8 to 100. None of the 7 failures in session D carries a hint, 0 of 7. A rule table loaded at session start would predict that, but the logs do not record rule versions, so it is an inference. Five sessions is the effective sample, and the tests across them have little power.

## Slide 53: Open Items Register (backup, not timed)

Backup. These are items that need me and that the repository cannot answer. Each row is something I still have to supply or run. Real-lab extraction accuracy is not measured. The scoring script passes a synthetic self-test, and I have not chosen the reports to label. The hardware benchmark and the Windows recording are mine to supply. Costs I state by my account, with no total, and token counts were never recorded. For the survey, five anonymous responses were collected, its ethics review was approved, and the results are informal. SmartMatch is the second project I compare against.

---

Main-slide total: 37:40.
