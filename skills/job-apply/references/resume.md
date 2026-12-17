# Resumes: tailored or standard, and how to tailor

## Which one to send

**Default: tailor per role from one master, within strict limits.** Keep a single master resume (the profile's entries, plus `resumes/master-resume.pdf`). For each application, build a one-page version that selects, orders and lightly rewords true bullets toward the posting. Tailoring here never adds facts; the build refuses to.

Why tailor: recruiters skim for the posting's core requirements in seconds, and many ATS searches rank on matching terms. Putting the most relevant true work first, in the posting's vocabulary where it honestly applies, raises the odds of a real read. The usual costs of tailoring (time, drift between versions, accidental overstatement) are what this skill automates or blocks: the plan only references profile entries, the build rejects unsupported words, and each version is saved with its application.

Use the master resume as-is when:
- the tailored plan would barely differ (same entries, same order), so the master is already a fit;
- the owner is sending many near-identical applications (same role family) and prefers speed;
- the owner asks for it.

Say which you chose in the review summary.

## Tailoring steps

1. **Pull the posting's requirements**: the 5-8 skills, responsibilities and outcomes it stresses most, in its own words. Note which are must-haves.
2. **Score profile entries** against them (`profile sources`). An entry earns its place by proving a requirement, not by being impressive in general.
3. **Select and order.** Most relevant role first within each section (keep each section reverse-chronological unless relevance strongly argues otherwise). Usually 2-4 bullets for the main roles and 1-2 for the rest. Include the projects that cover requirements the jobs don't.
4. **Reword lightly, only where it helps.** Allowed: lead with the result, use the posting's wording only where that term already appears in that bullet's source, trim. Not allowed: new numbers, tools, scope, titles or outcomes. The build checks every number and named term against that bullet's source (open a reworded bullet with the source's own verb or a plain one like "Built" or "Led"; any other capitalised first word is checked too), and every word of a section title or skills-line label against the profile, so keep those plain ("Experience", "Skills", "Languages"). Characters the PDF font can't print (letters outside Western European scripts, symbols like ≤ or ✓) are rejected too.
5. **Skills lines**: only items in the profile, ordered by relevance to the posting. Leave out ones that don't matter here.
6. **Summary (optional)**: one line, cited with `refs`, only if it adds focus.
7. **Write the plan** to the application's output folder and build:
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/jobkit.py resume build plan.json --out-dir <profile>/output/<app>/
   ```
   It writes `resume.pdf` and `resume.docx`, or explains what the profile doesn't support or how far past one page it runs. Fix and rebuild. Upload the PDF unless the form asks for Word.

## Plan format

```json
{
  "target": "Lumen Health - Backend Engineer",
  "summary": {"text": "Software engineer who builds Python and PostgreSQL services.", "refs": ["experience:fernwood"]},
  "links": ["github", "portfolio"],
  "sections": [
    {"title": "Experience", "entries": [
      {"ref": "experience:fernwood", "stack": ["Python", "FastAPI", "PostgreSQL"],
       "bullets": [
         {"ref": "experience:fernwood/1"},
         {"ref": "experience:fernwood/3", "text": "Cut the route dashboard's load time from 9 seconds to under 2 seconds with PostgreSQL indexes and query fixes"}
       ]}
    ]},
    {"title": "Projects", "entries": [{"ref": "projects:pantry-planner", "bullets": [{"ref": "projects:pantry-planner/2"}]}]},
    {"title": "Education", "entries": [{"ref": "education:psu", "details": ["gpa"]}]},
    {"title": "Skills", "lines": [{"label": "Languages", "items": ["Python", "Go", "SQL"]}]}
  ]
}
```

`links` picks which `[links]` appear in the header (default: all). `stack` shows a tools line under an entry (items must belong to that entry). `details` prints other fields of the entry exactly as the profile has them (`gpa`, `honors`, `certificates`, `coursework`) on a line under its heading; include the GPA only if `hooks.md` doesn't say to leave it out. A bullet without `text` is used verbatim.
