# The profile: format and intake

The profile is the only source of facts. It lives in a private folder that git ignores (`profile/` at the repo root when the skill runs from a git clone, otherwise `~/.job-apply/profile`, so a plugin update can't wipe it; `$JOB_APPLY_PROFILE` overrides). Create it with `jobkit.py profile init`, which copies `assets/profile-template/`. The template is blank: every fact comes from the owner. To move a profile between places (another computer, a new chat on claude.ai), `jobkit.py profile export` zips it and `jobkit.py profile import` loads the zip or attached files.

| File | Holds |
|---|---|
| `profile.toml` | contact, links, work authorization, preferences, education, experience, projects, awards, skills |
| `answers.toml` | standard answers (start date, how you heard, relocation...), EEO choices, saved custom answers |
| `hooks.md` | the owner's own direction on hooks, themes, tone and things to avoid |
| `resumes/` | master resume and CV files (the intake sources, and the standard upload) |
| `applications.csv` | the log, and the source of the tracker; written by `jobkit.py log` and `jobkit.py tracker` |
| `tracker.toml` | where the owner keeps their tracker (mode, sheet id, tab); written by `jobkit.py tracker sheet` |
| `output/` | per-application drafts, finals and tailored resumes |

## Format rules that matter

- Every `[[list]]` entry has an `id` (lowercase-hyphenated). Citations use it: `experience:acme`, `experience:acme/2` (second bullet), `projects:pantry-planner`, `answers.salary_expectation`.
- Bullets are complete, true statements: what was done, how, and the result with real numbers. Write them so they can be used on a resume as-is.
- `stack` lists the tools used *in that entry*. Resume skill lines and the trace check rely on it.
- Dates are `YYYY-MM` or `present`; `dates = "Expected May 2027"` overrides display.
- `draft = true` marks entries the skill drafted and the owner hasn't confirmed.
- EEO defaults are "Prefer not to say"; only the owner changes them.
- Any extra `[[section]]` with ids (volunteering, publications, research) becomes citable automatically.

## Intake: building the profile

The owner may hand you any mix of: a master resume, a CV, a portfolio or LinkedIn export, or a plain description of a job ("I was at Acme for a year, I ran the billing migration..."). In every case:

1. **Read the source fully.** For files in `resumes/`: PDFs with your file-reading tool; DOCX with your document tool or, on macOS, `textutil -convert txt -stdout file.docx`.
2. **Draft entries, one per role, project, degree or award**, copying facts exactly. Keep the owner's numbers and wording; tidy grammar only. If a CV and resume disagree (dates, titles, numbers), don't pick one: list the conflict for the owner.
3. **Mark every drafted entry `draft = true`**, and write them into `profile.toml`, merging with what's there. Don't duplicate an entry that already exists; extend it.
4. **Interview for gaps, briefly.** For a direct description, ask the few questions that turn it into strong bullets: what exactly did you build or change, with what tools, for whom, and what changed afterwards (with a number if they have one)? Never fill a gap with a plausible guess.
5. **Ask for the form basics** still missing after `profile check` (phone, location, work authorization, sponsorship, start date) and put them in `profile.toml` / `answers.toml`.
6. **Show the owner what you drafted**, entry by entry, and remove `draft = true` from those they confirm. Run `profile check` at the end.

## hooks.md: the owner's direction for writing

`hooks.md` is where the owner says what they want letters and answers to lead with: what they want to be known for, openers they like, which projects to favour for which kind of role, what they want next, tone, and what to avoid. Read it before every cover letter or short answer and follow it.

If it's empty, offer to help fill it: ask what work they're proudest of, what kind of team and problem they want next, and anything they never want mentioned. Facts the owner states in hooks.md are citable as `[[hooks]]`; their motivations ("I want to work on software for people outside tech") are often the only honest source for "why this company" answers.
