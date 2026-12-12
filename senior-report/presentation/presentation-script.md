# Presentation script: Asclexis senior report, narrated recording

Danny Tran. One section per slide, slides 1 to 36. Read the plain text aloud, exactly as written. Lines in italics are cues, not words to say. Numbers are spelled out the way they should be spoken.

> **How to record**
>
> - Record one WAV per slide, named `slide-01.wav` to `slide-36.wav`. Slide 5 has no `slide-05.wav`; record `slide-05-lead.wav` and `slide-05-out.wav` instead. That makes 37 files.
> - Leave about half a second of silence at the start and at the end of each file.
> - If you stumble, re-record the whole slide. Don't splice.
> - Read at a natural pace, as if you were presenting to the room. The estimates below assume about 145 words a minute.

## Timing

Word counts are counted by script from the spoken text only (headings, cues and the demo marker excluded). Targets come from the current 40-minute talk track.

| Slide | Title | Words | Est. at 145 wpm | Target |
|---|---|---|---|---|
| 01 | Asclexis | 50 | 0:21 | 0:25 |
| 02 | Two questions: one about the product, one about building it | 152 | 1:03 | 0:55 |
| 03 | The literature has benchmarks and trials; I have one engineering record and no controls | 149 | 1:02 | 0:55 |
| 04 | Extracted values land unverified until the patient checks them | 126 | 0:52 | 0:50 |
| 05 | LIVE DEMO | (three parts below) | | 5:00 in total |
| 05 lead | slide-05-lead.wav | 50 | 0:21 | 0:15 to 0:25 |
| 05 video | Demo video, existing narration | none | about 4:30 | |
| 05 out | slide-05-out.wav | 46 | 0:19 | 0:10 to 0:15 |
| 06 | Each profile has its own encrypted vault; the master database is plain SQLite | 140 | 0:58 | 0:55 |
| 07 | Four guards, and only one protects the default answer path | 140 | 0:58 | 0:55 |
| 08 | On November 26 I found six defects and fixed none | 138 | 0:57 | 0:55 |
| 09 | The two parsing steps can store a wrong value without warning | 107 | 0:44 | 0:45 |
| 10 | On 30 fresh synthetic pages the product path found 87.1% of values; Tesseract found 56.7% | 183 | 1:16 | 1:10 |
| 11 | Three ways a wrong value is stored with no warning | 161 | 1:07 | 1:00 |
| 12 | Phi-4-mini is the default; Qwen3-4B blocked 20 of 20 advice texts against 17 of 20, too few to rank | 156 | 1:05 | 1:05 |
| 13 | Generation ran 5 to 14% faster on the quiet box | 127 | 0:53 | 0:55 |
| 14 | Moving the citation marker into code: 1 to 5 cited answers of 20, one run, not an effect | 156 | 1:05 | 1:05 |
| 15 | On the dev set two local judges sit inside both bounds; none has run on the sealed set | 178 | 1:14 | 1:15 |
| 16 | Real-report accuracy: not yet measured | 110 | 0:46 | 0:50 |
| 17 | 89.6% of 4,027 commits fall in October and November | 141 | 0:58 | 1:00 |
| 18 | Which Claude Models the Commits Credit | 114 | 0:47 | 0:50 |
| 19 | Three steps: assistant, agent as committer, tiered program | 126 | 0:52 | 0:55 |
| 20 | The Harness Layers | 114 | 0:47 | 0:50 |
| 21 | Each queue item runs a gated loop with a standing review rule | 124 | 0:51 | 0:55 |
| 22 | 32 Backup Tests Passed; Four Defects Were Fixed in Three Days | 170 | 1:10 | 1:10 |
| 23 | Three May claims the repository contradicts | 122 | 0:50 | 0:55 |
| 24 | I reported a PHI-blocking hook in May; I find no record it was installed | 159 | 1:06 | 1:05 |
| 25 | My first search could not have found it | 118 | 0:49 | 0:55 |
| 26 | The 2.14% to 1.86% drop disappears on post-classifier rows | 173 | 1:12 | 1:15 |
| 27 | What the harness did, and what it cost | 165 | 1:08 | 1:10 |
| 28 | Half of Asclexis PRs merged within 2.1 hours; open time is not review effort | 110 | 0:46 | 0:50 |
| 29 | All 5 say agents write most changes; 3 say review lags | 113 | 0:47 | 0:50 |
| 30 | SmartMatch has more tests than Asclexis and no measured matching accuracy | 149 | 1:02 | 1:05 |
| 31 | On fictional data, 82.6% of scores are 0.0 or 0.3 | 110 | 0:46 | 0:50 |
| 32 | Open question: do strict harnesses limit capable agents? | 130 | 0:54 | 1:00 |
| 33 | Limits: one developer, one repository, synthetic accuracy only | 195 | 1:21 | 1:25 |
| 34 | Next steps, tied to the limits | 104 | 0:43 | 0:40 |
| 35 | What I can show, and what I can't | 146 | 1:00 | 0:55 |
| 36 | Thank you | 15 | 0:06 | 0:10 |
| | **Danny's voice, all 37 files** | **4767** | **32:53** | **32:40** (37:40 less the 5:00 demo slot) |
| | **With about 0.5 s of silence at each end of every file (+37 s)** | | **33:30** | |
| | **Whole video, adding the demo cut (about 4:30)** | | **38:00** | **37:40**; must stay under 40:00 |

| Section | Danny's voice |
|---|---|
| Opening (1 to 3) | 2:26 |
| The product, with demo lead-in and hand-off (4 to 8) | 4:25 |
| Evaluation: data and models (9 to 16) | 8:16 |
| The harness and its history (17 to 28) | 11:16 |
| Survey and the SmartMatch comparison (29 to 31) | 2:35 |
| Limits (32 to 34) | 2:58 |
| Close (35 to 36) | 1:06 |
## Slide 01: Asclexis

Target: 0:25

Hi everyone. I'm Danny Tran, and this is my senior project report on Asclexis. Asclexis is a lab-results assistant that keeps a patient's data and all of its computation on the patient's own machine by default. This talk is also the story of how I built it with coding agents.

## Slide 02: Two questions: one about the product, one about building it

Target: 0:55

Two questions drove this project. First, the product: can a patient get a private, cited view of their own lab history without the data leaving the machine — and where does it fail? Second, the process: what was it actually like to build that with coding agents and a strict harness, failures included, and what did it cost?

The evidence is one repository. Four thousand and twenty-seven commits, sixty-six point four percent of which carry a Claude co-author trailer. That's a floor on agent involvement — never authorship.

I'll start with the product and a demo, then cover what I measured, how it was built, and the limits. Three results to listen for: eighty-seven percent of values found on fresh synthetic pages, a green test suite that missed three defects, and a May claim I can't find. All accuracy figures are synthetic, most are in-sample, and I'll flag the one that isn't.

## Slide 03: The literature has benchmarks and trials; I have one engineering record and no controls

Target: 0:55

Before the product, let me place where this work sits. I'm not claiming any new technique. What I'm offering is one fairly complete record of a single developer building a health application with coding agents. This table takes three questions the field asks and puts what I have next to what others measured.

Does the harness matter? I never ran an ablation — I never removed parts of the harness to see which ones mattered. Do developers get faster? A randomised METR trial of sixteen experienced open-source developers found that tasks took about nineteen percent longer with AI allowed, even though the developers believed they'd been about twenty percent faster. That gap is why I count commits, gates and audits instead of how fast the work felt.

Can a small local model cite? The literature has benchmarks. I have a design, with no clinical validation and no user study.

## Slide 04: Extracted values land unverified until the patient checks them

Target: 0:50

Now the product itself. This strip is the whole flow in six steps. A patient imports lab reports into a vault belonging to one profile — text PDFs, scans, images, CSV files, or FHIR files, which is a standard health-data format. The app extracts values with rule-based code and runs OCR only if that profile has opted in.

Everything it extracts lands unverified. The patient checks each value against the original, and only then should anything downstream treat it as true. From there come trends, cited answers from the patient's own records — or no answer at all — and a redacted summary for a doctor visit.

The box at the bottom is an open gap: the doctor summary can still carry values nobody has verified.

## Slide 05: LIVE DEMO

Target: 5:00 in total (lead-in about 0:20, demo video about 4:30, hand-off about 0:12)

### slide-05-lead

Rather than describe that flow, let me show it. What you're about to see is a recorded walkthrough from my own machine, with the real local model running and a made-up patient. One thing to watch for: only one step calls the language model. See if you can spot which.

>>> DEMO VIDEO: 5-min cut (C2, C3, C4, C5, C11), existing narration, ~4:30 <<<

### slide-05-out

Only the explanation called the model — twelve and a half seconds. The hemoglobin answer used no model at all, took about a tenth of a second, and printed its sentence twice. That's a display bug, not yet fixed. Now, where does all this data live?

## Slide 06: Each profile has its own encrypted vault; the master database is plain SQLite

Target: 0:55

It lives on the patient's machine. This table shows where. By default there are no network calls in product code paths — I confirmed that from the source and the tests. On November twenty-sixth I also ran the backend suite with outbound connections blocked, and every logged attempt went to the machine itself. That run doesn't cover subprocesses or model runners, though. The two exceptions are the embedding-model download and an opt-in runner that's off by default.

The master database holds profile names, password hashes and the audit log in plain SQLite. Each profile's vault is SQLCipher when it's available, and document files use AES-GCM with the profile key — not the per-document keys my May report claimed.

What's not done: key rotation, multi-factor authentication, an HTTP test of the cross-profile guards. And most backend tests run with encryption off.

## Slide 07: Four guards, and only one protects the default answer path

Target: 0:55

Keeping data local is one promise. Giving no medical advice is another, and that rests on four guards, each with its own blind spot. The first card explains what you saw in the demo: the default assistant path doesn't call a language model at all. It builds answers from templates with every sentence tied to a source row, so it can promise a citation or it abstains.

The other three guards are narrower. Eleven prohibited-pattern regexes block diagnosis and dosing. A verifier checks claims against sources. But both of those guard only the legacy path — the one that does call a model. Redaction sends the doctor summary out at strict.

At the bottom: a CI gate passes seventy-four of seventy-four golden cases. But the same process that wrote the guard also wrote those cases, so the result is in-sample.

## Slide 08: On November 26 I found six defects and fixed none

Target: 0:55

In-sample cases only test what their author imagined. On November twenty-sixth I wrote fresh checks on synthetic text. They found six defects, and I fixed none. The redaction module is a file I only change with explicit sign-off, so I changed nothing in it.

Strict redaction leaves a medical record number in place because the name rule swallows the word MRN. The questions export returns identifiers unredacted, and it isn't one of the two exports exempt from redaction. A synthetic FHIR export fails the R4 schema check. A range printed as under one hundred is stored as a lower bound of one hundred.

The last two, marked with a dagger, are classifier tests only. The advice classifier missed twenty-five of thirty new phrasings, and the injection patterns caught none of twenty. I haven't tested those end to end.

## Slide 09: The two parsing steps can store a wrong value without warning

Target: 0:45

That range defect sits in the data pipeline — and that's where the second part of the talk begins: data and models. Here's how a file becomes a number on a chart. It's uploaded, hashed, encrypted and stored in the vault, then it branches. CSV and FHIR files go to a structured parser with no OCR. Text PDFs go to a rule-based extractor, and scans go through OCR only if the profile has opted in.

Everything lands unverified. OCR rows are capped at zero point seven confidence, below the review threshold, so every OCR document needs manual checking. The three defects in orange are silent wrong values.

## Slide 10: On 30 fresh synthetic pages the product path found 87.1% of values; Tesseract found 56.7%

Target: 1:10

How often does the pipeline find the values at all? Everything on this chart is synthetic. The question is recall: of the values printed on a page, how many does it find?

The top two rows are thirty fresh pages with four hundred and twenty values. The product path, with OCR on, found eighty-seven point one percent, with an interval of about eighty-four to ninety. Five of the values it found were stored wrong, with no warning. Tesseract, the open-source OCR engine, found fifty-six point seven percent. These fresh pages are the one result that isn't in-sample.

The bottom row — the hollow dot — is the ten pages I tuned on, at ninety-two point one percent. The drop to the fresh pages is about five points, but its interval runs from minus nine point nine to plus one point three, which includes zero. I can't show the old figure was optimistic.

Values cluster within pages, so every interval here is too narrow, and Tesseract is my only baseline. Nothing on this slide says how the pipeline does on a real lab report.

## Slide 11: Three ways a wrong value is stored with no warning

Target: 1:00

Those silent wrong values deserve a closer look, because a wrong number is worse than a missing one. The line at the top: normalisation maps lab test names to thirty-nine standard names through ninety-four synonym strings. Unit conversion covers nineteen analytes, and twenty have none. Those counts come from the code — they're not an accuracy estimate.

The table shows three ways a wrong value gets stored silently. Cholesterol of one-eighty, with a printed range of under two hundred, is stored with a lower bound of two hundred — so a normal result shows as below range, flagged abnormal. A CSV value written with a decimal comma, five comma two, becomes fifty-two: ten times too large. And OCR read a chloride of ninety-eight as eighty-six.

None of these is fixed. Each fix needs a decision about the rows already stored, and I haven't made that decision. The golden gate still passes with the first one present because it never checks ranges.

## Slide 12: Phi-4-mini is the default; Qwen3-4B blocked 20 of 20 advice texts against 17 of 20, too few to rank

Target: 1:05

From reading values to the models. Every model call goes through one facade, ModelRunner, with two named exceptions. The mid-tier default is Phi-4-mini. Three Gemma 4 tiers are still placeholders in the code, and none of the six chat model files is hash-checked.

This table is the only direct comparison of the two candidates: Qwen3-4B against Phi-4-mini, on CPU, with thinking off. Qwen3 blocked all twenty advice texts it should have blocked. Phi-4-mini blocked seventeen. A Fisher exact test — my own calculation — gives a p of zero point two three. Too few to rank, although three misses matter for safety. The two speed tools also disagree by one point seven to two times, so I don't trust the absolute speeds.

How did I choose? By my account, Phi-4-mini became the mid tier in September, before either model had run on my machine. A later recorded decision kept it and made Qwen3-4B a measured option.

## Slide 13: Generation ran 5 to 14% faster on the quiet box

Target: 0:55

Speed is the other half of choosing a model. I measured both models on the CPU in two states, three repetitions each. A quiet box means load-checked — a load average under one point five before each run, with nothing else running. The loaded runs saw nine to eighteen.

Grey dots are the loaded repetitions; blue are the quiet ones. On the left, generation ran five to fourteen percent faster on the quiet box. On the right, prompt reading looks twenty-eight to eighty-seven percent faster, but the source marks the loaded cells as not usable for comparison.

Prompt reading is the likelier cause of a slow chat on a busy machine, but I didn't time the steps inside a chat, and each state is a single day.

## Slide 14: Moving the citation marker into code: 1 to 5 cited answers of 20, one run, not an effect

Target: 1:05

Speed matters less if the answer can't be trusted — so, citations. This is the older chat path, the one that calls a language model. A question is embedded offline, the top ten chunks from the profile's own vault come back, the model answers in a fixed JSON format, code writes the citation marker, and five checks validate the answer or it abstains.

That fourth step is the key change. Early versions asked the model to write the marker itself, and small local models mostly abstained. Pull request one eighty-five moved the marker into code. Whether a chunk actually supports the sentence is still the validator's job, and I never measured whether retrieval finds the right chunks.

After the change, qwen3 eight-B went from one to five cited answers out of twenty. That five comes from a comment on the pull request because the result file isn't in the repository. It's one run, not an effect.

## Slide 15: On the dev set two local judges sit inside both bounds; none has run on the sealed set

Target: 1:15

Citations deal with grounding. Advice is harder. The advice rules are regular expressions, and a rephrased question can get around them. A planned second check would ask a local model — a judge — whether an answer gives medical advice, and withhold the answer unless the judge replies exactly ALLOW within two seconds. Thinking models spent their three output tokens reasoning, so two of them withheld forty of forty and thirty-nine of forty answers.

This chart uses a development set: one hundred and eighty texts that should be blocked and one hundred and seventy-five that should pass. The recorded bounds are at least ninety percent recall and at most five percent of safe texts blocked. On this set only qwen3 eight-B and gemma3 twelve-B sit inside both bounds, and the set is too small to rank them. Fine-tuned Laya, the squares, kept its recall but blocked fifteen to thirty percent of safe text.

Two caveats. An AI model wrote these labels, and no human checked them. No judge has run on the sealed set, and none is merged.

## Slide 16: Real-report accuracy: not yet measured

Target: 0:50

All of that brings me to the number this talk doesn't have. Real-report accuracy — not yet measured. The plan exists. It hasn't started.

I'll label my own lab reports field by field. How many reports is not yet decided, and the labelling and scoring stay on my machine. For each field I'll report precision, recall, and value and unit accuracy, each with a Wilson ninety-five percent interval and the count beside it. An OCR-plus-rules baseline gets scored on the same reports. Pages used for tuning won't be reused, and any fix gets re-scored on held-out reports.

Until then, I have no measurement of extraction accuracy on real lab reports.

## Slide 17: 89.6% of 4,027 commits fall in October and November

Target: 1:00

That closes the product side. The rest of this talk turns to the second question: how it was built. Asclexis began as a semester project called HealthCentral, and in May I wrote two reports about it. The history starts with a seventy-file import, so it can't show how the project was built before that point.

This chart is commits per month on main. The longest pause is thirty-four days, from August fourth to September seventh — that's why August looks low. Then October and November hold eighty-nine point six percent of all commits. That jump coincides with October fifteenth, when I moved to a queue of tasks worked by agents, what I call the build program.

The name changed in July because HealthCentral collides with a health-media brand. The rename is partial — three hundred and twenty-two files still say HealthCentral.

## Slide 18: Which Claude Models the Commits Credit

Target: 0:50

Which models made those commits? The only record is the co-author trailer, and it's just a proxy. It names the model a session credited, which may not be the model that ran each step — many steps run in helper agents that never commit.

Opus 4.5 and 4.6 cover January to early March. April and May have none. June brings Opus 4.8, July brings Fable 5, Sonnet 5 and Opus 5. Opus 5.5 starts in late September, with Sonnet 5.5 and Haiku 5.5 from October. The right column counts commits — Opus 5.5 is credited on about fourteen hundred, Sonnet 5.5 on seven hundred and fifty-four, and Haiku 5.5 on two hundred and seventy-nine.

## Slide 19: Three steps: assistant, agent as committer, tiered program

Target: 0:55

Those models line up with three dated steps, moving from writing code to orchestrating it. First, January to May: a person with an assistant, ninety-six commits. Second, June twenty-third to October twenty-first: an agent as committer, three hundred and sixty-four commits authored as Claude — which undercounts agent work.

Third, a tiered program, with tiers from September twenty-eighth and the queue from October fifteenth. In the table, L0 is the main session on Opus 5.5, and it never edits product code. L1 runs one batch in its own worktree and pull request. At L2, a Sonnet implementer works test first, and an Opus reviewer is read-only — never the implementer.

Whether more agents helped is untested. Showing that would take the same work done two ways.

## Slide 20: The Harness Layers

Target: 0:50

All of that runs inside what I call the harness — everything around the model that lets agents work without me watching each step. The oldest layer is at the bottom. The constitution, the two rules files, dates from June thirteenth. The thirty-six skills came ten days later, and the one MCP server, Serena, two days after that. The five newest layers, from subagents up to the mod, all appeared within seventeen days in October.

Some of this is enforced; some is convention. Four of the five subagents are read-only because Claude Code enforces tool lists. But the implementer's write scope isn't enforced, and the patient-data rule checks file names and locations, not contents.

## Slide 21: Each queue item runs a gated loop with a standing review rule

Target: 0:55

Each item in that queue runs through a gated loop. First comes a plan check on Opus — the gate before any code gets written. The spec and its dependencies must be merged, and every question I reserved must have a recorded answer. Many of those records were written down by an agent from my replies, so I treat them as records, not as my sign-off. The check shows only that an answer exists — it can't tell who wrote it.

Then implementation on Sonnet, test first, with Haiku running the tests. Opus reviews for at most three rounds, then re-runs the checks. Two standing rules sit around all of it: the reviewer is never the implementer, and safety-sensitive rows take a stricter path.

## Slide 22: 32 Backup Tests Passed; Four Defects Were Fixed in Three Days

Target: 1:10

Gates like that exist because of incidents. This is the one that taught me to ask what a test would fail to notice. Backup landed on July twenty-eighth, all thirty-two backup tests passed, and three defects were already in place. The timeline shows them, plus a fourth that one of the fixes introduced.

A restore overwrote the shared master database. Every restore request failed with HTTP four hundred because the access check looked for a profile ID the route didn't have — and the tests called the handler as a plain function, so the access check never ran. The download carried other profiles' password hashes because the isolation test only looked at file names. Then the fix that scoped the download made a scoped restore delete every other profile. All four were fixed in three days, by July thirty-first, and the fixes reached main on September seventh.

The response was a rule: route tests go through HTTP. Five thousand three hundred and fifty tests collect today. That's size, not quality.

## Slide 23: Three May claims the repository contradicts

Target: 0:55

That incident was in the code. The next ones were in my own writing. My May reports made claims about the repository, and three of them don't hold. They said every byte sat in AES-256 SQLCipher with per-document keys. In fact, the key is per profile, and the master database is plain SQLite. They said the app never uploads patient data — but an opt-in external runner was already in the code in February. It's off by default with strict redaction, so that claim is true by default and false as written. And of the four MCP servers listed, only Serena is configured.

Other claims held up: the FastAPI and React split, JWT authentication, a human verification step, and binding to localhost.

## Slide 24: I reported a PHI-blocking hook in May; I find no record it was installed

Target: 1:05

The May claim I most need to correct is this one. My report said a PreToolUse hook scans for patterns that look like PHI — protected health information — and blocks any tool call that would send them to a network. I checked it three ways.

First, the hook registry, which I measured. The only hook configuration on main has three entries, all running a logger that blocks nothing. There's no PreToolUse entry. Second, the history, also measured: the earliest commit that mentions PreToolUse is a research document from September ninth. Third, an audit record of my own machine's configuration — it lists hooks only for other tools and has no hit for the scanner or any PHI term. I can cite that record, but I can't re-run it.

I described the hook as wired, and I find no record it was ever installed. One that lived only on my machine, outside git — that I can't rule out.

## Slide 25: My first search could not have found it

Target: 0:55

Here's the uncomfortable part. My first search could not have found it. I read an empty search of the dot-claude folder and the gitignore file as conclusive. But git ignored dot-claude from February twelfth, and nothing under it was committed before July first. A settings file with a hook would have been invisible to git, so that search proved nothing. The conclusion rests mainly on the third check — the one I can't re-run.

Five other May anecdotes have the same shape, like a JWT leak in a log line. None has a matching artifact. I can't show they happened, and I wrote them as fact.

The repository's later rule says it plainly: run verification; never assert it.

## Slide 26: The 2.14% to 1.86% drop disappears on post-classifier rows

Target: 1:15

Running verification is also how I judged my own self-improvement loop. The loop proposes small rule changes from my agents' failure logs, and two of its hints reached main.

I split the logs at the merge of one hint, pull request three forty-one. On all rows, tool failures went from two point one four to one point eight six percent. That looks like a drop. But one session, recorded before the failure classifier existed, holds thirty-one percent of the before-rows and fails at two point seven eight percent. On the rows after the classifier, the rate is one point eight five before and one point eight six after. The rate ratio is one — the drop was a baseline effect. For the specific failure type the hint targeted, I can't tell the change from none.

It's also uncontrolled: five sessions, one holding ninety-three percent of the after-rows. The best result was a closed hole — a candidate could delete failure-catalogue rows and still pass every check. That hole was closed on November second.

## Slide 27: What the harness did, and what it cost

Target: 1:10

What did the harness do, and what did it cost? First, the caveat on the slide: this is observed, not causal, because I never built without the harness.

On the plus side: the green-suite incident became a rule, and ninety-three of two hundred and forty test files now use the HTTP helper. The failure catalogue grew from eight to twenty-four modes, each ending in a command. Gates fail closed, and the security gate is fixed. Required checks rose from five to seven, plus a permission gate that a pull request can't edit. A planner closed the loop's own gate hole before anything used it. Splitting the end-to-end tests cut the median CI run from about forty-two minutes to about twenty-four.

The costs are at the bottom. About two in five merges since October are bookkeeping. One one-line change took three hundred and eighty-two thousand tokens. And I can't tell the loop's effect from none. Whether the harness raised throughput or quality — I didn't measure.

## Slide 28: Half of Asclexis PRs merged within 2.1 hours; open time is not review effort

Target: 0:50

One thing I can measure is how fast pull requests merged. I pulled open-to-merge times for both repositories from GitHub on November twenty-fourth. Half of the Asclexis pull requests merged within two point one hours, against four point one for SmartMatch. The seventy-fifth percentiles are closer — about eleven and twelve hours. In both, about eighty-eight percent merged within a day.

My account is that as the agents got more capable, review became the bottleneck, and five recorded decisions widened agent merging. These numbers fit that impression. But open time is not review effort, and GitHub's comment counts leave out comments on code lines. I can't tell where review happened.

## Slide 29: All 5 say agents write most changes; 3 say review lags

Target: 0:50

To see whether others report the same thing, I ran a short survey: fifteen anonymous, voluntary questions, answered so far by five practitioners. It's a convenience sample from my network, all self-reported, so it can't stand for the industry, and every interval is wide. By my account, the survey's ethics review was approved.

All five say agents write over seventy-five percent of their changes and that pull request volume is up. All five rely on tests or linters more than on reading the diff. Three say review hasn't kept up, and three have merged an agent change they later found wrong. That's consistent with my record — but it isn't evidence for it.

## Slide 30: SmartMatch has more tests than Asclexis and no measured matching accuracy

Target: 1:05

That brings me to the comparison with SmartMatch — a second repository I worked in alongside Asclexis. It's a rebuild of a speaker-and-event matching tool that grew out of a hackathon I won in April, into a class module at Cal Poly Pomona, where I led two teammates and the agents.

Its own check command passes all nine gates, with more than twelve thousand tests collected — over twice as many as Asclexis. One integration test fails because its fixture freezes the clock at November second. But it has no measured matching accuracy and no committed load-test results. Its live use and its real users rest on my word.

Both repositories are mostly agent-assisted: about two-thirds of Asclexis commits and seventy percent of SmartMatch's carry a co-author trailer. I didn't establish that either project influenced the other, and the hooks and agents I wrote for SmartMatch were never committed.

## Slide 31: On fictional data, 82.6% of scores are 0.0 or 0.3

Target: 0:50

What I could run on SmartMatch's own code is a simulation on fictional data. It uses the classroom-exercise scorer, not the speaker-and-event matcher, and Northline and Harbor are made-up events.

On the left are all three thousand six hundred scored pairs. Eighty-two point six percent score exactly zero or exactly zero point three, so a ranked list on these scores is mostly ties.

On the right, a mass-email simulation over a thousand random seeds. Harbor averages more sign-ups — about twelve against ten and a half — but it's ahead in only fifty-eight point five percent of seeds. The coefficients are assumed, not fitted, so nothing here describes real students.

## Slide 32: Open question: do strict harnesses limit capable agents?

Target: 1:00

Now for the limits, starting with the open question I'd most like answered: do strict harnesses limit capable agents? This is not a finding — it's a hypothesis with two halves. Early strict rules, like tests first, may have helped weaker agents work reliably. Later, as models improved, some of that narrowness may have cost throughput. I've measured neither half.

For the second half: a one-line task cost three hundred and eighty-two thousand tokens and thirty-seven minutes. But that's one analysis of eighteen runs with no written method. Against it, the rules file grew from forty-one to eighty-nine lines as models improved, and required checks rose from five to seven.

Settling it would take the same build tasks under two harness setups with the same reviewers. I didn't run that.

## Slide 33: Limits: one developer, one repository, synthetic accuracy only

Target: 1:25

That's the limit of one question. These are the limits of the whole project. One developer, one repository. The agent share is counted from commit trailers — a lower bound. All accuracy figures are synthetic. Three informal testers used the app for about a month, which isn't a study, and no clinicians have evaluated it. It has no regulatory clearance.

On data: the only real data was my own lab reports. By my account, the cloud agents saw only synthetic data and tests. Nothing enforced that — the patient-data gate checks file names, not content, and I can't say what a model provider retains from anything it was given.

On cost, again by my account: Claude Pro at twenty dollars a month from December twenty twenty-five. Codex and Cursor were free through education accounts. Then Claude Max at a hundred dollars a month, reimbursed from October to December twenty twenty-six by SmartMatch's AI Fast Grant. I didn't record token use.

I make no legal claim. I designed as if HIPAA applied, but an app that explains lab results sits close to the FDA's general-wellness line, so offering it to others would need that analysis first.

## Slide 34: Next steps, tied to the limits

Target: 0:40

Each of those limits points to a next step. Real-report extraction is planned and not started — I'll label my own reports and score them locally against a baseline. The six defects from November twenty-sixth are still open. I'll choose a fix order, and each stored-value fix needs a decision about the rows already there. After that come a recording of the Windows setup, hardware benchmarks, and the first real Apple and Garmin exports, decoded locally.

The work continues as open development with no commercial aim. Any cloud or HealthKit integration waits for an explicit decision about local-first, and I would disclose that change.

## Slide 35: What I can show, and what I can't

Target: 0:55

Back to the two questions. Does the product work? I built a lab assistant that's local by default, keeps every value unverified until a person checks it, and cites or abstains. On thirty fresh synthetic pages it found eighty-seven point one percent of values. Where it fails: six defects from my November re-checks, none fixed, and real-report accuracy not yet measured.

What did building it with agents do? A green suite hid three backup defects, and the harness turned that into a rule. I find no record the hook I reported in May was installed, and no evidence my self-improvement loop helped. The harness made claims checkable, at a real cost in bookkeeping and tokens. Whether it raised throughput or quality — I never measured.

Claude agents helped me draft this talk. I checked every claim against the repository, and I'm responsible for all of it.

## Slide 36: Thank you

Target: 0:10

Thank you for watching. I'm Danny Tran, and I'd be happy to take any questions.

---

## Totals

- Danny's voice, all 37 files, at 145 words a minute: about 32:53, against a target of 32:40 (37:40 less the 5:00 demo slot).
- With half a second of silence at each end of every file: about 33:30.
- Adding the demo cut of about 4:30: about 38:00, under 40:00.
- Every main slide is within 15 percent of its target. The closest to the edge are slide 2 (1:03 against 0:55, +15 percent) and slide 35 (1:00 against 0:55, +9 percent). The hand-off after the demo runs about 0:19, slightly over its 0:10 to 0:15 window, and slide 36 runs 0:06 against 0:10, inside the 10-second allowance for short slides.

## Discrepancies

Where the 40-minute talk track and the report disagree, this script follows the report.

1. **Slide 6, the network check.** The talk track says "the repository shows no run with the network blocked". The report (Part I §2 and the Results table) records that on 2026-11-26 the backend suite was run with outbound sockets and DNS blocked and logged: 5,327 passed, 20 failed, and all 8 logged attempts went to 127.0.0.1, with subprocesses and model runners not covered. The script says the run happened, that every logged attempt went to the machine itself, and that it doesn't cover subprocesses or model runners.
2. **Slide 29, survey ethics.** The talk track says "The survey's ethics review was approved." The report says "By my account, the survey's ethics review was approved." The script uses the report's wording.
3. **Slide 30, hosting.** The talk track says SmartMatch's "documents describe one Google Cloud virtual machine". The report says its runbook "says nothing is deployed to managed cloud" and that its live use and real users rest on Danny's word. The script drops the virtual-machine sentence and keeps "its live use and its real users rest on my word".
4. **Slide 32, how long the required checks took to rise.** The talk track and the slide said "five to seven in twelve days". The report gives five on 2026-11-01 and seven from 2026-11-12, which is eleven days. The slide now reads "in 11 days". The script says only that required checks "rose from five to seven", without a day count.
5. **Slide 5, demo timing.** The talk track's run-sheet says no real answer had been timed on the demo machine and plans a 40-second fallback. The recording results now show the hemoglobin answer in about 0.1 seconds with no model call, and one model call, in the explanation step, of 12.5 seconds. The script uses the measured figures.
