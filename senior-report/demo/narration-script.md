# Narration script: Asclexis demo walkthrough

Read one chapter per file. Save each as `C0.wav` … `C13.wav`, 48 kHz mono, into `senior-report/video/narration/`.

- Leave about one second of silence at the start and end of each file.
- If you stumble, re-record the whole chapter rather than patching it.
- Read at a relaxed pace. The time beside each chapter is how long that part of the video runs. Your reading can be shorter; the editor holds the picture to fit. If you run long, the editor extends the last frame.
- Everything on screen is a synthetic patient, so the script says "the patient", not "my".

---

## C0 · Intro (about 30 s)
*On screen: landing page, then About.*

This is Asclexis, a lab-results assistant that runs on one computer. Everything you'll see belongs to a made-up patient. The assistant explains records and cites them. It doesn't give medical advice, and by default nothing here goes to the cloud.

## C1 · Create a private profile (about 50 s)
*On screen: setup form, the one-time recovery code, the overview.*

Creating a profile creates an encrypted vault for that one person. This recovery code is shown once. Without the code and the password, the record can't be opened, and I'd rather show that on screen than hide it.

## C2 · Upload documents (about 90 s)
*On screen: the inbox, with a lab PDF, a glucose CSV, a FHIR bundle, a visit summary, the same PDF again, then a text file.*

Four kinds of input. A lab PDF is read as text on this machine. A portal CSV and a FHIR bundle, a standard health-data format, bring their values in directly, with no OCR step. A visit summary gives medication changes, tests ordered and follow-ups. Uploading the same file twice gets a duplicate warning, and the app still imports it, which you'll see on the chart in a moment. A file type it doesn't support is refused with a reason. Every value it extracts starts out unchecked.

## C3 · Verify what the machine read (about 60 s)
*On screen: the verify queue, a row expanded to its source sentence, "Verify observation".*

This is the step that matters most. Each value shows the exact sentence it came from, and I confirm it against the original. Until a value is checked, the trend chart marks it as unverified and the FHIR export leaves it out. I'll check the rest off camera, so the next chapters have verified data.

## C4 · Results and trends (about 70 s)
*On screen: the glucose trend, hovering the chart, "Explain this result".*

This is glucose over time, from a PDF and a CSV together. There are five points because the lab PDF went in twice on purpose. The explanation is in plain language, based on this value and its reference range, and it lists its sources. If no local model is installed, this panel says so instead of guessing.

## C5 · Ask, with citations (about 90 s)
*On screen: stricter safety mode on, "What is my hemoglobin level?", the sources, the dosing question refused, a follow-up question.*

Every sentence in an answer has to be tied to a record, or the assistant declines to answer. In the stricter mode the sources are visible without a click. A question about changing a dose is refused, not answered. The follow-up question uses a read-only tool over the patient's tasks, and its answer has to carry citations too.

*If the answer on screen is weak or the assistant declines, add one line, as recorded:* "The model didn't ground that one well, and I'm leaving it in rather than re-recording until it looks good."

## C6 · Follow-ups from a visit note (about 60 s)
*On screen: care tasks, suggestions quoted from the visit summary, "Add to checklist", one marked done and undone.*

Follow-ups come from the document, in the clinician's own words. If the note gives no clear date, the task has no date and says to check the timing. A task only exists once I accept it.

## C7 · Timeline (about 35 s)
*On screen: the timeline.*

Labs, visits, medication changes and tasks, in one order. Each card links back to its source and shows whether it was checked. Items with no date wait in their own tray. The app doesn't guess dates.

## C8 · Search (about 40 s)
*On screen: search for "glucose", then "lisinopril", then the command palette.*

Search runs inside the encrypted profile database. Nothing is sent anywhere to find a result.

## C9 · Medications (about 60 s)
*On screen: add a medication, log a dose, the detail page, reminders, the reconciliation panel.*

There's a medication tracker, a dose log and reminders. The reconciliation panel compares the visit note with the patient's list. The note says to start lisinopril, and the list doesn't have it, so it's shown as a suggestion. The list never changes unless I make the change.

## C10 · Pinboards (about 50 s)
*On screen: create a pinboard, pin a timeline card, "Create packet".*

A pinboard gathers the records for one concern. The focused packet is only put together after I confirm, and its text is redacted before it's written.

## C11 · Doctor summary and exports (about 80 s)
*On screen: tick "Questions for Clinician", "Generate Summary", "Full Preview" showing "Redaction level: strict", the visit-prep packet, the FHIR bundle, the CSV and JSON note.*

The doctor summary goes to someone else, so it's redacted at the strict level. Redaction works by matching patterns, and in my re-checks it missed one identifier format, so I don't treat it as a guarantee. One known gap is right here: the questions for the clinician are not redacted yet, and I haven't fixed that. The visit-prep packet and the FHIR bundle need confirmation and are redacted. The patient's own CSV and JSON download are the exception. That's their own full copy, and the page says so.

## C12 · Privacy and control (about 60 s)
*On screen: the settings tabs, lock and unlock, a second profile that starts empty.*

New recovery codes can be issued here after entering the password again. The cloud runner is off by default, and if someone turned it on, text sent through it would be redacted at the strict level. Locking removes the key from memory. A second profile starts empty, because each profile is its own encrypted file.

## C13 · Close (about 25 s)
*On screen: the overview, dark theme.*

Educational, grounded and cited. Not medical advice. By default, the data stays on this computer.

---

Total reading time is about 8 to 9 minutes at a relaxed pace. The video runs about 13 to 14 minutes, because the picture also covers the app's own actions and the chapter cards.
