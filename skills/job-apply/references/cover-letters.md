# Cover letters

A cover letter earns a second look at the resume. It's read in about 30 seconds, so it has to be short, specific to this company and role, and backed by proof only the owner has.

## Shape: 250-350 words, four short paragraphs

1. **Hook (2-3 sentences).** Open with something specific that connects the owner to *this* company or role: a real observation about the product or problem, a result of the owner's that mirrors what the team needs, or a true reason from `hooks.md`. The reader should know within two sentences why this letter could only have been written for them.
2. **Proof (two or three points).** The owner's most relevant work for this posting's main requirements, each with what they did and what changed, with numbers from the profile. Map each point to a requirement in the posting, but don't list requirements back.
3. **Fit (1-3 sentences).** Why this team and role are the next step, in the owner's real terms (from `hooks.md` or what they've told you).
4. **Close (1-2 sentences).** A clear, confident next step: an invitation to talk about a specific thing. No begging, no "thank you for your consideration" as the last line.

Address it to a named person if the posting names the hiring manager; otherwise "Dear <Company> hiring team,". Sign with the owner's name.

## Method

1. Read `hooks.md`: which hooks the owner likes, what to lead with for this kind of role, what to avoid.
2. List the posting's three most important requirements and pick the profile entries that best prove them (`profile sources --grep ...`).
3. Pick the hook. Try two or three candidate openers and keep the most specific true one. A good test: would it still make sense with another company's name in it? If yes, it's too generic.
4. Draft with `[[source-id]]` citations.
5. Run the trace check:
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/jobkit.py trace cover-letter.draft.md --posting posting.txt \
     --company "<Company>" --role "<Role>" --min-words 250 --max-words 350 --out cover-letter.txt
   ```
6. Re-read it as the hiring manager. Cut any sentence that would survive unchanged in a letter to a different company.
7. Deliver it as the form needs: pasted text, or a PDF/DOCX (the text in `cover-letter.txt`; if a file upload is required, export it with your document tools or ask the owner).

## Banned (they signal a template)

"I am writing to express my interest in", "I am excited to apply", "passionate", "dynamic", "fast-paced environment", "team player", "self-starter", "detail-oriented", "think outside the box", "hit the ground running", "leverage my skills", "synergy", "I believe I would be a great fit", "your esteemed company", "perfect candidate", "Thank you for your time and consideration" as the final line, and repeating the resume line by line.

## Examples (fictional owner, see tests/fixtures/jordan)

### Good

Posting: Tidewater Grid, Data Engineer. Builds load forecasts for regional utilities; stack Python, Airflow, SQL; wants someone to "make our nightly pipelines boring".

> Dear Tidewater Grid hiring team,
>
> Your posting asks for someone to make nightly pipelines boring. At Fernwood Logistics that was my summer: I moved 14 nightly cron jobs into Airflow with retries and alerts, and the dispatch team stopped spending part of every week re-running them by hand.
>
> Reliable data work is mostly unglamorous, and it's the part I like. At Fernwood I also added PostgreSQL indexes and query fixes that took the route dashboard from 9 seconds to under 2, because dispatchers were waiting on it all day. Outside work I built Trailcast, a Go tool that merges NOAA forecasts with trail elevation data. It runs on AWS Lambda for under $1 a month, so joining messy external data on a schedule, cheaply, is familiar ground. And as a teaching assistant I wrote autograder tests in Python for six assignments. I write the test before I trust the pipeline.
>
> I want my first full-time role to be on a small team that owns production systems end to end, working on software for people outside tech. A utility forecasting the next day's load fits both.
>
> I'd like to talk about how you run backfills and data-quality checks today, and where the nightly jobs still need a human.
>
> Jordan Rivera

Why it works: the hook quotes the posting's own phrase and answers it with a matching result in the next sentence. It has three proof points, each with a real number or concrete detail, a fit paragraph built from the owner's stated goals, and a specific close. About 250 words.

### Bad

> Dear Hiring Manager,
>
> I am writing to express my interest in the Data Engineer position at your esteemed company. As a passionate and detail-oriented recent graduate, I believe I would be a great fit for your dynamic, fast-paced team.
>
> Throughout my academic and professional career, I have developed strong skills in Python, SQL, Spark and dbt. I am a self-starter who thrives in collaborative environments and I am eager to leverage my skills to drive impactful results.
>
> Thank you for your time and consideration. I look forward to hearing from you.

Why it fails: the opener fits any job; "Spark" and "dbt" come from the posting, not the profile (the trace check rejects them); there's no proof, no numbers and no company detail; it's all cliché, with a passive close.
