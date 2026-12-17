# Finding postings

Goal: a shortlist of postings that match the owner's `[preferences]`, are verifiably from the past 7 days, and aren't already in the log.

## What the owner can give you

- **A listing page**: a company careers page, an ATS board (`job-boards.greenhouse.io/<co>`, `jobs.lever.co/<co>`, `jobs.ashbyhq.com/<co>`, `<co>.wd5.myworkdayjobs.com/...`), or a search results page on a board that permits it. Go through it page by page.
- **Links**: one or many posting URLs. Check each one.
- **Companies or a role to look for**: find each company's careers page (search "<company> careers"), then treat it as a listing page.

LinkedIn, Indeed and similar boards prohibit automated use. If the owner points you at one, don't click through it with browser automation. Ask them to paste the links they're interested in, then find the same job on the company's own careers page or ATS and apply there.

## Going through a listing page

1. **Prefer the board's public JSON feed when there is one.** It's faster, gives exact dates, and is published for this purpose:

   | ATS | Feed | Posting date field |
   |---|---|---|
   | Greenhouse | `https://boards-api.greenhouse.io/v1/boards/<board>/jobs` | `first_published` (not `updated_at`, which changes on edits) |
   | Lever | `https://api.lever.co/v0/postings/<company>?mode=json` | `createdAt` (epoch milliseconds) |
   | Ashby | `https://api.ashbyhq.com/posting-api/job-board/<board>` | `publishedAt` |

   Workday has no public feed; read its listing page, which shows "Posted Today / Yesterday / N Days Ago / 30+ Days Ago".
2. **Otherwise read the page in the browser.** Collect, for each posting: title, location, URL, and the date text exactly as shown. Follow "Next" / "Load more" / page numbers until you run out of pages, or until a listing sorted newest-first shows postings clearly older than 7 days. Cap it at about 10 pages and tell the owner if you stopped early.
3. **Pre-filter by title and location** against `[preferences]` (target roles, locations, remote, employment type, excluded companies). Keep borderline titles; let the owner decide.
4. **Get a date for every remaining posting.** If the listing shows none, open the posting and look, in this order:
   - JSON-LD `datePosted`. In the browser, run:
     ```js
     [...document.querySelectorAll('script[type="application/ld+json"]')]
       .flatMap(s => { try { const j = JSON.parse(s.textContent); return Array.isArray(j) ? j : (j['@graph'] || [j]); } catch { return []; } })
       .filter(j => j['@type'] === 'JobPosting').map(j => ({title: j.title, datePosted: j.datePosted}))
     ```
   - visible text such as "Posted 3 days ago" or "Posted on Dec 3, 2026".
   - nothing: leave `posted` empty; the posting will be unverified.

   "Updated" or "Closes" dates are not posting dates. Don't use page modification headers, sitemaps or URL guesses either.
5. **Write the candidates** to `<profile>/output/search-<YYYY-MM-DD>.json` as a list of `{"url", "company", "role", "posted", "date_source"}` (plus `"job_id"` and `"location"` when the posting shows them) where `posted` is the raw value (ISO date, epoch, or the label text) and `date_source` says where it came from ("greenhouse first_published", "json-ld", "listing text").
6. **Classify**:
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/jobkit.py posts filter <profile>/output/search-<date>.json
   ```
   `recent` means the oldest possible age is ≤ 7 days. "1 week ago" can mean 7-13 days, so it's `unverified`. `in-log` means you've already handled that job (same posting, or same company and job ID); the output shows its status. A same or similar role at the company under another job ID stays in its group, with a note in its reason.

## Presenting the shortlist

Show three groups:

- **Recent and new**: company, role, location, posted date and its source, URL. These are the candidates.
- **Unverified**: with the reason (no date shown, ambiguous label). The owner can check one and tell you its date; record what they said as the date source.
- **Counts only** for stale and already-logged postings, unless the owner asks for the list.

Ask which to apply to. Log the ones they pick as `found` (`log upsert --status found ...`, with `--job-id` and `--location` when you have them; they show on the tracker as Not applied) and the ones they reject as `skipped` with a short note, so the next search doesn't resurface them. Then go to `filling-applications.md` for each one, one at a time.
