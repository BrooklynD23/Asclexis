# Narration script: Asclexis demo walkthrough

Read one chapter per file. Save each as `C0.wav` … `C13.wav`, 48 kHz mono, into `senior-report/video/narration/`.

- Leave about one second of silence at the start and end of each file.
- If you stumble, re-record the whole chapter.
- Speak at a relaxed, conversational pace, as if showing a classmate. The time beside each chapter is how long that part of the video runs. The editor fits the picture to your voice: it trims waiting time where you finish early, and holds the frame where you run long.
- Everything on screen is a made-up patient. "I" is me using the app on their behalf.

Total: about 1,600 words, roughly 11 minutes of speech.

---

## C0 · Why this exists (about 30 s on screen; fine to run to 60 s)
*On screen: landing page, then About.*

Lab results usually arrive as PDFs that are hard to read and harder to track over time. Most tools that explain them ask you to upload your results to someone else's server. Asclexis takes the other route. It's a lab-results assistant that runs on your own computer, keeps each person's records in an encrypted vault, and answers questions only from those records, with a source for every sentence.

In the next few minutes I'll create a profile, import some documents, check what the app read, and then look at trends, questions, follow-ups and what you can share with a doctor. Everything you'll see belongs to a made-up patient. And one ground rule: the app explains records, it never gives medical advice.

## C1 · A private profile (about 50 s)
*On screen: setup form, the one-time recovery code, the overview.*

Everything starts with a profile. When I create one, the app creates an encrypted vault that holds only this person's records. A second person on the same computer would get a separate vault.

This recovery code is shown once. Without the code or the password, the record can't be opened. Not by me, and not by anyone who copies the file. That's the point, but it also means a lost password and a lost code mean lost data, and I'd rather say that on screen than bury it in a settings page.

## C2 · Getting documents in (about 90 s)
*On screen: the inbox, with a lab PDF, a glucose CSV, a FHIR bundle, a visit summary, the same PDF again, then a text file.*

Now some documents. The app takes four kinds. First, a lab report as a PDF. Its text is read right here on the computer. Nothing is uploaded.

Second, a CSV of glucose readings, like the export a patient portal gives you. Third, a FHIR bundle, which is the standard format health systems use to exchange records. Both of those carry their values directly, so there's no reading of a scanned page involved.

Fourth, a summary from a doctor's visit. From that, the app picks out medication changes, tests that were ordered and follow-ups.

If I upload the same PDF again, I get a duplicate warning. The app still imports it, and you'll see the effect on a chart in a minute. A file type it doesn't support is refused, with a reason.

One thing matters more than the rest of this chapter: every value the app pulls out of these files starts out marked as unchecked.

## C3 · Checking what the machine read (about 60 s)
*On screen: the verify queue, a row expanded to its source sentence, "Verify observation".*

That brings us to the step I care about most. Software that reads documents makes mistakes, so nothing it extracts is trusted until a person checks it.

Here, each value sits next to the exact sentence it came from, and I confirm it against the original. Until I do, the trend chart marks the value as unverified, and the export to other health systems leaves it out. There's also a button that checks a whole document at once. It's faster, but it's only as careful as the person clicking it.

I'll check the remaining values off camera, so the next chapters have something verified to work with.

## C4 · Trends, and an explanation in plain language (about 70 s)
*On screen: the glucose trend, hovering the chart, "Explain this result".*

With values checked, the app can show them over time. This is glucose, combining the PDF and the CSV. There are five points instead of four, because the lab PDF went in twice on purpose. A duplicate warning tells you, but it doesn't stop you.

"Explain this result" asks a language model running on this computer for a plain-language explanation. It's based on this value and its reference range, and it lists its sources. In this recording that took about twelve seconds. If no model is installed, the panel says so instead of making something up.

## C5 · Asking questions (about 90 s)
*On screen: stricter safety mode on, "What is my hemoglobin level?", the sources, the dosing question refused, a follow-up question.*

Next, the assistant. I've turned on the stricter safety mode, which shows the sources right under each answer.

When I ask for the hemoglobin level, the answer comes back almost instantly. That's because, by default, the assistant doesn't use a language model at all. It builds the answer from checked records, and every sentence carries the record it came from. If it can't support a sentence, it declines to answer. You'll notice the sentence appears twice. That's a display bug I haven't fixed yet.

Now a question I don't want it to answer: whether to change a medication dose. It refuses, because that's medical advice.

The last question asks which follow-ups are still open. To answer it, the assistant uses a read-only tool over the patient's task list, and that answer has to carry its sources too.

## C6 · Follow-ups from a visit (about 60 s)
*On screen: care tasks, suggestions quoted from the visit summary, "Add to checklist", one marked done and undone.*

Those follow-ups come from the visit summary I imported earlier. The app quotes the doctor's own words rather than paraphrasing them.

If the note doesn't give a clear date, the app leaves the date empty and says to check the timing, rather than inventing one. Nothing lands on the checklist until I accept it. Here I add one, mark it done, and undo that, because people change their minds.

## C7 · One timeline (about 35 s)
*On screen: the timeline.*

The timeline puts labs, visits, medication changes and tasks in one order. Every card links back to the document it came from, and shows whether it was checked. Anything without a date waits in its own tray, again because the app doesn't guess dates.

## C8 · Search (about 40 s)
*On screen: search for "glucose", then "lisinopril", then the command palette.*

Search works the way you'd expect, by test name or by medication. The difference is where it runs. It searches inside the encrypted profile on this computer, and nothing leaves the machine to find a result. There's also a keyboard shortcut that jumps anywhere in the app.

## C9 · Medications (about 60 s)
*On screen: add a medication, log a dose, the detail page, reminders, the reconciliation panel.*

The medication tracker is simple: a list, a dose log and reminders. The more useful part is this reconciliation panel. It compares the visit summary with the patient's list. The note says to start lisinopril, and the list doesn't have it, so the app shows that as a suggestion. It never edits the list by itself. Any change is mine to make.

## C10 · Pinboards (about 50 s)
*On screen: create a pinboard, pin a timeline card, "Create packet".*

A pinboard gathers everything about one concern, here blood pressure, so it's in one place before an appointment. When I'm ready, I can turn it into a short packet. The app asks me to confirm first, and it removes identifying details from the text before the packet is written.

## C11 · Sharing with a doctor (about 80 s)
*On screen: tick "Questions for Clinician", "Generate Summary", "Full Preview" showing "Redaction level: strict", the visit-prep packet, the FHIR bundle, the CSV and JSON note.*

This is where data leaves the app, so it's where I'm most careful. The doctor summary goes to another person, so identifying details are removed at the strictest level.

I want to be clear about the limits here. That removal works by matching patterns, and when I re-checked it, it missed one way of writing a record number. So I don't treat it as a guarantee. And the questions-for-the-clinician section isn't redacted yet. That's a known gap, and it's on my list.

The visit-prep packet and the FHIR file both ask for confirmation and are redacted. In my re-check, the FHIR file also didn't fully pass the official schema, which is another fix I owe. The one deliberate exception is the patient's own CSV and JSON download. That's their full copy of their own data, and the page says so.

## C12 · Privacy and control (about 60 s)
*On screen: the settings tabs, lock and unlock, a second profile that starts empty.*

A few controls to finish. New recovery codes can be issued here, but only after entering the password again.

There's an optional connection to a cloud model. It's off by default, and if someone turned it on, text sent through it would be redacted at the strictest level first.

Locking the profile removes its key from memory, so the data can't be read until someone unlocks it. And a second profile starts completely empty, because each profile is its own encrypted file.

## C13 · What this shows (about 25 s on screen; fine to run to 50 s)
*On screen: the overview, dark theme.*

That's the whole loop: import, check, understand, ask and share, all on one computer. If there's one idea behind the design, it's that nothing should be trusted just because software produced it. That's why every value waits for a person to check it, and every answer shows where it came from.

What I haven't done yet is measure how accurately it reads real lab reports. Everything here is synthetic. That's my next step. Thanks for watching.
