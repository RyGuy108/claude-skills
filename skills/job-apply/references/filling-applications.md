# Filling an application

One application at a time, from opening the posting to the owner's decision.

## 1. Before touching the form

- Confirm the posting is `recent` (see `finding-posts.md`), or that the owner verified its date.
- `jobkit.py log check --url <posting url> --company <c> --role <r> --job-id <j>` (the job or requisition ID on the posting, if it shows one). When the owner keeps a tracker sheet, sync it first so jobs they added by hand count (`tracking.md`). It exits 1 only for a `same-job` match: the same posting, or the same company and job ID whatever the title. If that row is `submitted`, stop: it's a duplicate. A `same-role` or `similar-role` line with exit 0 is the same company with the same or a similar title under another job ID, usually a repost for another location: mention it to the owner and carry on. For a `same-job` row with any other status (found, drafted, declined, skipped), tell the owner and continue only if they say so.
- Save the posting text to `<profile>/output/<date>-<company>-<role>/posting.txt`; the trace check cites it.
- `jobkit.py profile check` must pass with no errors.

## 2. Prepare the materials

- **Resume**: tailored or master; see `resume.md` for the decision and the build.
- **Cover letter**: when the form has a cover-letter field or upload, or the owner asked; see `cover-letters.md`.
- **Short answers**: one per free-text question; see `short-answers.md`. Read every question on the form first so the answers don't repeat each other or the cover letter.

## 3. Inventory the form

Open the application page in a tab inside the browser's tab group (see SKILL.md on keeping it open), save its URL to `form-url.txt` in the output folder, and list every field before filling anything: label, type (text, textarea, select, radio, checkbox, file, date), required or not, options, and any length limit (`maxlength`, or "max 500 characters" in the label). Multi-page forms (Workday) have a page per step; inventory each step as you reach it.

Map each field to a source:

| Field kind | Source |
|---|---|
| name, email, phone, location, address, links | `[contact]`, `[links]` |
| work authorization, sponsorship, clearance | `[work_authorization]` |
| school, degree, dates, GPA | `[[education]]` (GPA only if the form asks) |
| employer history (Workday "My Experience") | `[[experience]]` titles, orgs, dates; bullets as the description |
| how did you hear, start date, relocation, salary, over 18 | `[answers]` |
| gender, race, veteran, disability and other EEO | `[eeo]`: pick the option meaning the stated choice; "Prefer not to say" maps to "Decline to self-identify" / "I don't wish to answer" |
| free-text questions | drafted short answers |
| resume / cover letter upload | generated files, or `resumes/master-resume.pdf` |

If a **required** field has no source, don't guess and don't pick the most plausible option. Collect all such fields and ask the owner in one message. Offer to save recurring ones under `[custom]` in `answers.toml`. Leave **optional** fields with no source blank. Salary with no saved answer is always a question for the owner.

Checkboxes that only attest the application itself ("I certify this information is true and complete") may be ticked while filling, because nothing is sent before approval; list each one under **Flags** in the review summary so the owner's approval covers it. Anything that consents to more than the application (a background or credit check, marketing messages, sharing data with third parties, an arbitration agreement) is a question for the owner even when it's required.

## 4. Fill

- Fill field by field with the browser tools (see SKILL.md). For selects and radios, choose the exact option text that matches the source.
- Upload files with the file-upload tool. Many ATSs (Greenhouse, Lever, Ashby, Workday) parse an uploaded resume and autofill fields: upload first, then check and correct every autofilled value against the profile.
- After filling, read the form back and compare each value with what you intended. Fix anything that didn't stick (a date picker, a combobox that needs a click on the option).
- If you meet a CAPTCHA, bot check, login or account-creation wall, stop and ask the owner to do that step themselves in their browser. Continue once they say it's done. Workday usually needs the owner to sign in or create an account first.

Site notes:
- **Greenhouse**: single page; custom questions sit below the standard fields; EEO is a separate voluntary block at the end.
- **Lever**: single page; "Additional information" is a free-text box, so use it for the cover letter if there's no cover-letter field and the owner wants one included.
- **Ashby**: single page; often has resume autofill; some questions are yes/no toggles.
- **Workday**: multi-step wizard (My Information → My Experience → Application Questions → Voluntary Disclosures → Review). Save and continue at each step; never press the final Submit without approval.

## 5. Review summary, then stop

Present this and wait. Don't press submit, and don't treat silence, "thanks" or "looks good so far" as approval.

```markdown
## Review: <Company> — <Role>
Posting: <url> · posted <YYYY-MM-DD> (<date source>) · log: <new / previous status>
Form: <application url>

| Field | Value | Source |
|---|---|---|
| First name * | Jordan | contact.name |
| ... every field, filled or blank, required marked * ... |

**Short answers** (each in full, with characters/limit and its trace result)
**Cover letter** (in full, word count, trace result; how it's attached)
**Attachments**: resume.pdf (tailored for this role / master), cover-letter.pdf ...
**Left blank** (optional, no source): ...
**Needs your answer**: ... (or "none")
**Flags**: draft profile entries used, trace warnings, anything unusual on the form

Reply "submit" to submit this application, or tell me what to change.
```

## 6. On the owner's reply

- **"Submit" / "approve" / "go ahead" for this application**: press submit once. Confirm the confirmation page or message appeared, then `log upsert --url <posting url> --company <c> --role <r> --job-id <j> --location <l> --status submitted --posted <date>` (the date applied defaults to today). Tell the owner it went through, and quote the confirmation text. Then update their tracker as `tracking.md` says (a new row, or the Status cell set to Applied).
- **Changes**: make them, re-read the form, and show the summary again. Approval is for the version they saw.
- **No / not now**: `log upsert --status declined` (or `drafted` if they want to come back to it). Leave the form unsubmitted.
- Leave the tab open either way; the owner closes it.
- If submitting fails (validation error, timeout), report exactly what the page says. Don't retry in a loop, and don't log it as submitted until you see a confirmation.
