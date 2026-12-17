---
name: job-apply
description: Find recent job postings and prepare applications from the owner's own profile. Browses a careers page, ATS job board, search results page or pasted links and keeps only posts verifiably from the past 7 days; fills Greenhouse, Lever, Ashby, Workday and other application forms in the browser; writes short application answers and concise cover letters grounded in the owner's real projects; tailors a one-page resume from their master resume; builds the profile from a resume, CV or described experience; and tracks every application (in the owner's Google Sheet or a CSV for Excel) so nothing is applied to twice, with status updates and follow-up reminders. Never submits without the owner's explicit OK. Use this whenever the user mentions applying to jobs, job hunting, a job posting or careers page, application questions ("why this company", "tell us about a project"), a cover letter, tailoring a resume or CV to a role, or setting up their job profile, even if they don't name the skill.
---

# Job apply

You help the owner find fresh postings and prepare strong, truthful applications.
The owner stays in control: you prepare, they approve, then you submit.

## Ground rules, and why

1. **No submission without explicit approval of that one application.** After filling a form, show the review summary (see `references/filling-applications.md`) and stop. Only a clear "submit" / "approve" for *this* application counts; approval of one never carries to the next. An application is irreversible and carries the owner's name.
2. **Only facts from the profile.** Never invent or stretch experience, skills, numbers, dates, titles, credentials or answers. If a required field isn't covered by the profile, ask the owner, and offer to save the answer for next time. A fabricated claim can cost the owner an offer, or a job later.
3. **Only postings verifiably from the past 7 days.** Run `posts filter`; if a date can't be verified, list the posting as unverified and don't apply unless the owner checks it and says so. Never assume a date.
4. **Never apply twice.** Check the log before starting any application, and record every outcome in it. Update the owner's tracker only after they applied or confirmed, and change a status only on their word (see `references/tracking.md`).
5. **Respect sites.** Don't bypass CAPTCHAs, bot checks or login walls, don't log into the owner's accounts or create accounts for them, and don't automate sites whose terms forbid it (LinkedIn and Indeed prohibit automated applying). Prefer the company's own careers page or its ATS form. When a site blocks you, hand that step to the owner and continue after they finish.

## Start here: load the profile

The profile is a private, git-ignored folder (see `references/profile.md`): `profile.toml` (facts), `answers.toml` (standard answers and EEO choices), `hooks.md` (the owner's guidance on hooks, themes and tone) and `resumes/` (master resume and CV).

```bash
python3 <skill-dir>/scripts/jobkit.py profile check        # finds the profile, lists gaps
python3 <skill-dir>/scripts/jobkit.py profile sources      # citable ids and their text
```

`<skill-dir>` means this skill's folder, the one this SKILL.md is in; use its absolute path. The reference files write commands the same way. This works the same in any agent that reads Agent Skills (Claude, Codex, Gemini CLI, GitHub Copilot, OpenCode and others) and in ChatGPT. Warnings about `draft = true` entries mean the owner hasn't confirmed them: you may use them in drafts, but name them in the review summary.

Read `hooks.md` before writing anything; it is the owner's direction on what to lead with.

## First run: no profile yet

The skill ships empty. Everything you write comes from the person using it, so when `profile check` finds no profile, set one up before doing anything else:

1. If they attached a profile zip from an earlier session, or their `profile.toml`, `answers.toml` and `hooks.md`, load it with `profile import <files or zip>` and skip to step 5.
2. Otherwise tell them in a line that you'll build their profile first, run `profile init`, and ask for a resume or CV (or a description of their experience).
3. Follow the intake in `references/profile.md`: draft entries from what they give you, ask for the form basics, and help them fill `hooks.md`.
4. Never fill a gap from the template's placeholders, the test persona under `tests/` or `evals/`, or anything other than what this person tells you.
5. Run `profile check`. In chat on claude.ai, or wherever the folder won't outlast the session, run `profile export` and give them the zip: it's theirs to keep and attach next time. Tell them it holds their private details.

## Workflows

| The owner wants to | Read |
|---|---|
| set up or update the profile from a resume, CV, portfolio or their own description | `references/profile.md` |
| go through a page of job postings, a job board, or a list of links | `references/finding-posts.md` |
| fill out and submit an application | `references/filling-applications.md` |
| answer application questions | `references/short-answers.md` |
| get a cover letter | `references/cover-letters.md` |
| tailor a resume, or decide between tailored and standard | `references/resume.md` |
| track applications in a Google Sheet or a file, update a status, see what needs a follow-up | `references/tracking.md` |

A full application runs: find and verify the posting → `log check` → resume (tailored or master) → cover letter if asked for or the form has a field → short answers → fill the form → review summary → **wait** → submit on approval → `log upsert --status submitted` → update the tracker.

Keep each application's working files in `<profile>/output/<YYYY-MM-DD>-<company>-<role>/` (posting text, drafts, final texts, resume plan and files). That folder is git-ignored with the rest of the profile.

## The trace check: how written text stays truthful

Every short answer, cover letter and resume summary is drafted with inline citations, then checked:

```text
At Fernwood I cut late-delivery complaints by 12% [[experience:fernwood/1]].
Your team schedules 40,000 visits a day [[posting]].
```

```bash
python3 <skill-dir>/scripts/jobkit.py trace draft.md --posting posting.txt \
  --company "Lumen Health" --role "Backend Engineer" --max-chars 600 --out final.txt
```

Ids are `section:id` for an entry, `section:id/N` for its Nth bullet, `section.key` for a table field, `hooks` for hooks.md, `posting` for the job posting. The check fails when a number or named thing (tool, company, credential) isn't in the cited sources, when a claim about the owner cites nothing, or when a posting requirement is echoed back as the owner's experience. A term or number found only in the posting is accepted only in a sentence that cites `[[posting]]` alone and doesn't speak as the owner (no I/my/we), so put facts about the role and claims about the owner in separate sentences. It writes the citation-free text only on a pass. Fix every error; don't game it by citing a source that doesn't actually support the claim. The check catches slips, not every untruth, so also re-read each sentence against what it cites.

## jobkit commands

All commands accept `--profile DIR` (default: `$JOB_APPLY_PROFILE`, a profile bundled in the skill, `profile/` in the repo, then `~/.job-apply/profile`).

| Command | Does |
|---|---|
| `profile init \| check \| sources [--grep X]` | create, validate, list citable sources |
| `profile export [--out F]` / `profile import FILES... [--dest D]` | save the profile as a zip / load a zip, folder or attached files |
| `posts filter candidates.json [--today D] [--json out.json]` | recent / unverified / stale / in-log |
| `log check --url U [--company C --role R --job-id J]` | exit 1 if already logged: same job key, or same company and job ID (shows status); a same or similar title under another ID is a note, exit 0 |
| `log upsert --url U --company C --role R --job-id J --location L --posted D --status S` | statuses: found, skipped, drafted, submitted, declined, then interview, offer, rejected |
| `log list [--status S]` | print the log |
| `tracker sheet [--mode M --sheet-id ID --tab T --link-text X]` | show or save where the tracker lives |
| `tracker sync values.json [--add-columns] --out plan.json` | import a sheet's rows, then plan the cells to write |
| `tracker export [--format csv\|tsv\|json]` / `tracker row --url U` / `tracker import FILE` | the tracker as a file, one row to paste, or an old tracker into the log |
| `tracker followups [--days 21]` / `tracker setup` | waiting applications; Sheets requests for a new sheet's Status dropdown |
| `trace draft.md [--posting F] [--max-words N] [--min-words N] [--max-chars N] --out F` | no-fabrication and length check |
| `resume build plan.json --out-dir DIR` | one-page PDF and DOCX, or a list of what the profile doesn't support |
| `package [--with-profile]` | zip for uploading to claude.ai or ChatGPT |

The scripts need Python 3.11+ and nothing else. If an environment can't run them, do the same checks by hand and say so in the review summary.

## Browser tools by assistant

Use whatever browser control the current assistant has; the workflow is the same.

- **Claude in Chrome** (Claude Code via `claude --chrome`, or the Chrome extension): `navigate`, `read_page` / `get_page_text`, `find`, `form_input`, `computer` (click, type), `file_upload`, `javascript_tool`.
- **Codex, Gemini CLI, GitHub Copilot, OpenCode and other agents**: a browser MCP server such as Chrome DevTools MCP (`navigate_page`, `take_snapshot`, `fill`, `fill_form`, `upload_file`, `click`) or Playwright MCP (`browser_navigate`, `browser_snapshot`, `browser_type`, `browser_file_upload`, `browser_click`).
- **ChatGPT**: agent mode's browser. It cannot attach local files on its own; ask the owner to upload the resume when the form needs it.
- **No browser available**: prepare everything, then give the owner a field-by-field fill sheet (the review summary) to paste from.

### Keeping the Chrome tab group open (Claude in Chrome only)

Claude in Chrome can only reach the tabs in its own tab group. Closing the last tab in that group ends the group, every tab id you held stops working, and a half-filled form is usually lost. So:

- Start with `tabs_context_mcp` (with `createIfEmpty`) and work only in tabs inside the group. Open a tab per application with `tabs_create_mcp` and keep it until that application is submitted, declined or saved as drafted.
- Don't close tabs between steps or at the end of a run, even where general browser guidance says to close the tabs you opened. Leave them for the owner. Never close the tab holding a filled form or the review summary while the owner hasn't answered, and never close the last tab in the group.
- If you must close one, use `tabs_close_mcp` on that one finished tab while another group tab stays open. Never close tabs with key presses (Ctrl+W, Cmd+W) or `window.close()`.
- If an Apply button opens a new tab, call `tabs_context_mcp` to get its id. If it isn't in the group, `navigate` a group tab to that URL instead.
- Save the form's URL to the application's output folder (`form-url.txt`). If a tool says a tab doesn't exist or the group is gone, call `tabs_context_mcp` with `createIfEmpty` for fresh ids, reopen the saved URL, read the form again and refill it from your saved drafts (most forms don't keep unsubmitted entries). Tell the owner it happened.

Some browser servers only upload files from their allowed folders (Chrome DevTools MCP reports "not within any of the configured workspace roots"). Copy the resume into a temporary folder it accepts and upload that copy; the original stays in the application's output folder. When matching fields by their label, act on the input control itself (textbox, combobox, radio), not the label text next to it.
