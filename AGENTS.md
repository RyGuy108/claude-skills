# Agent skills in this repository

This repo holds skills for AI agents. Each one is a folder under `skills/` with a `SKILL.md` in the open Agent Skills format (https://agentskills.io/specification). If your agent loads skills on its own, install the folder as the README says. If it doesn't, use this file.

## How to use a skill

1. Pick the skill whose description below fits the task.
2. Read its `skills/<name>/SKILL.md` in full and follow it. The YAML front matter at the top says what the skill is for; the rest is the instructions.
3. Files the skill mentions (`scripts/`, `references/`, `assets/`) are relative to that skill's folder. Read a reference file only when the instructions point to it. `<skill-dir>` in a command means the skill folder's path.
4. Scripts are plain Python. Install a skill's `requirements.txt` first if it lists packages.
5. Where a skill names a kind of tool (web search, a browser, a paper search), use whatever your agent has; where it has none, do that step by hand or ask the user, and say so.

## Skills

| Skill | Use it when |
| :- | :- |
| `skills/prior-art-check` | Before calling a computed math result (a bound, exact value, sequence term, construction or design) new. |
| `skills/kdp-print-kit` | Making or checking Amazon KDP print covers and interiors, or sizing a Kindle ebook cover. |
| `skills/tech-outreach` | Reaching out to a company or hiring team for a technical role by building a small project or PR for them first. |
| `skills/job-apply` | Finding recent job postings and preparing applications, answers, cover letters and resumes from the user's own profile. |
| `skills/tech-interview-coach` | Preparing for a software engineering, quant or technical PM interview: research, mock rounds and review. |

None of these skills sends, posts, submits or pays for anything without the user's explicit OK.
