# Read-aloud script: Asclexis, 5-minute talk

Danny Tran. Six slides, timed to 5:00. Speaking pace about 150 words per minute, plus 5 seconds to change slides, rounded to 5 seconds.

## Slide 1: The Problem (0:00 to 0:40)

I’m Danny Tran, and this is Asclexis, a local-first assistant for lab results. I’ll show the product, then two claims of mine that failed a check, and one number I can stand behind.

Two problems started it. The cloud tools I found want an upload, and I wanted the explanation without one. And coding agents helped build this: 66.4 percent of 4,027 commits carry a Claude co-author trailer, which shows an agent contributed, not how much. So I want to know which parts work.

## Slide 2: The Product, Local by Default (0:40 to 1:20)

A patient imports a lab report, a PDF, scan, CSV or FHIR file. The app extracts values, mostly with ordinary rules, and every value lands unverified until I confirm it against the original. Then trends, answers from a model on the same machine that must cite my records or abstain, and a redacted doctor summary.

The dashed box is the default: data and computation stay on the machine, in an encrypted vault per profile. Two exceptions: the embedding-model download, and an opt-in cloud runner, off by default, with strict redaction.

## Slide 3: A Green Suite That Missed Three Defects (1:20 to 2:25)

In July the backup feature landed green: all 32 backup tests passed, with three defects in place. Restore returned HTTP 400 for every request, because its access check read a path parameter the route lacks. The download shipped every other profile’s password hash and audit trail. And a restore overwrote the shared master database. The tests called the handler as a plain function, so the access check never ran, and the isolation test only looked at file names. All three were fixed by July 31 and reached main on September 7.

Route tests that check access or status codes now go through HTTP, and 93 of 240 test files use a helper. Every test gets one question: what would this fail to notice? The failure catalogue grew from 8 to 24 modes. CI also has gates that can turn red, but the same process wrote the guard and the cases, so they are in-sample.

## Slide 4: The Hook I Could Not Find (2:25 to 3:15)

My May report said a PreToolUse hook scans for patterns that look like PHI and blocks any tool call that would send them to a network. It would have been a strong privacy control, so I checked.

The registry on main has three hook entries, none PreToolUse, and the script only logs. The earliest commit mentioning PreToolUse is a research document from September 9. My own machine’s settings have other PreToolUse hooks, none for PHI, though I can’t re-run that check. My first git search was too weak: git ignored .claude from February 12, and the hook settings were first committed on October 10.

So I can find no record the hook was ever installed.

## Slide 5: 87.1% of values found on 30 fresh synthetic pages; Tesseract found 56.7% (3:15 to 4:15)

This is the one number I can stand behind, and it is synthetic. I generated 30 fresh pages with 420 lab values and ran the product path with OCR on. It found 366, which is 87.1 percent, with a 95 percent Wilson interval of 83.6 to 90.0. Tesseract, an open-source OCR engine, found 238, or 56.7 percent. Five of the 366 were stored wrong with no warning.

I tuned the pipeline on ten earlier pages, where it found 92.1 percent. The fresh figure is five points lower, but the interval on that difference includes zero, so I can’t show the old figure was optimistic.

Values cluster within pages, so these intervals are too narrow. Real-report accuracy is not yet measured, and I quote no figure for real documents. A separate regression check passes 28 of 28, which says nothing about accuracy.

## Slide 6: What Held Up, What Didn’t, What Is Next (4:15 to 5:00)

What held up is the design: local by default, every value stored unverified, answers that cite or abstain. What didn’t: a green suite hid three defects, I can find no record of a hook I reported in May, and six defects I found on November 26 are still unfixed. Next, I score my own lab reports locally, with a baseline.

The point to keep: a passing check is not evidence until I ask what it would miss.

Claude agents helped me draft this. I checked every claim against the repository, and I am responsible for all of it.

Total: 5:00 (0:40 + 0:40 + 1:05 + 0:50 + 1:00 + 0:45).
