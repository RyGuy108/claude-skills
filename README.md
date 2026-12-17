# shanks-agentic-skills

Skills by Ryan Shankar for Claude and other AI agents. Each skill is a folder under `skills/` with a `SKILL.md`, written to the open [Agent Skills](https://agentskills.io/specification) format, so the same folder works in the Claude app, Claude Code, OpenAI Codex, Gemini CLI, GitHub Copilot, OpenCode and any other agent that reads that format. Agents that don't read skills can still use them through [AGENTS.md](AGENTS.md).

## Skills

| Skill | What it does |
| :- | :- |
| [prior-art-check](skills/prior-art-check/SKILL.md) | Run before calling a computed math result (a bound, exact value, sequence term, construction or design) new. It searches every likely source (OEIS, arXiv, forward citations, Zenodo and GitHub, the field's own tables, old literature), reads the tables themselves, labels the claim with one of five labels, and ends with a list of paywalled papers to fetch. |
| [kdp-print-kit](skills/kdp-print-kit/SKILL.md) | Builds and checks Amazon KDP print files. It works out cover size and spine width for any KDP trim, page count and paper, builds a 300 DPI wraparound cover PDF (or a template with guides for Canva and similar tools), makes a Kindle ebook cover, and preflights cover and interior PDFs for the problems KDP rejects files for. Needs Python packages: `pip install -r requirements.txt` in the skill folder. |
| [tech-outreach](skills/tech-outreach/SKILL.md) | Cold outreach for engineering roles that leads with work. It researches a company or job post with dated sources, proposes small projects that fit the company's real problems, builds the chosen one in your own repo with tests and CI (or prepares a small upstream PR), drafts short notes to the right person, and tracks follow-ups. It never sends or posts anything itself. |
| [job-apply](skills/job-apply/SKILL.md) | Finds postings from the past 7 days and prepares truthful applications from your own profile: short answers, cover letters and a tailored one-page resume. Fills Greenhouse, Lever, Ashby and Workday forms in the browser, tracks every application, and never submits without your OK. Set up your profile first: `python3 scripts/jobkit.py profile init` in the skill folder. |
| [tech-interview-coach](skills/tech-interview-coach/SKILL.md) | Interview prep for software engineering, quant, forward deployed engineering and technical PM roles: live company research, a round-by-round plan, mock rounds (coding, debugging, system design, mental math, behavioral and more) with code run against tests, rubric scoring, and spaced review of missed problems. Based on [noamseg/interview-coach-skill](https://github.com/noamseg/interview-coach-skill) (MIT); see its [CREDITS.md](skills/tech-interview-coach/CREDITS.md). |

### Claim labels used by prior-art-check

- **New as far as checked**: no earlier source found; lists the sources searched and the best earlier value.
- **Improves known bound**: cites the earlier best and gives both values.
- **Independent reproduction**: the same value or object was already published or posted; cites it with its date.
- **Derivable from known work**: follows from an existing entry or theorem; cites it and says how.
- **Unverified**: a likely source couldn't be read; says which, and makes no novelty claim until it is.

### kdp-print-kit

![Sample KDP cover with guides](docs/kdp-print-kit-sample-preview.png)

A sample 8.5 x 11 in, 120-page cover built by the kit, shown with its guides (bleed, trim, safe area, spine folds, barcode box). Every KDP number lives in `skills/kdp-print-kit/specs.json` with the help page it came from. Four values aren't confirmed on KDP's own pages: the hardcover wrap, board and spine allowances (third-party figures; read hardcover sizes from KDP's cover calculator), the barcode box offset, the standard color spine thickness, and whether spine text needs at least 79 or more than 79 pages. Run the tests with `python -m pytest skills/kdp-print-kit/tests`.

### tech-interview-coach

The skill's scripts are plain Python, so these are real runs of `scripts/coach.py` in a terminal (the solution, answers and review cards are samples).

![coach.py check running tests, a stress test and a scaling test on a buggy interval-merge solution](docs/tech-interview-coach/code-check.png)

1. **Bug:** the sample solution uses `<` instead of `<=`, so intervals that only touch are not merged.
2. **Hidden test:** the failing hidden case is reported by name only; its input and expected output stay hidden.
3. **Stress test:** compared with a brute-force reference on 300 random inputs, it reports the smallest input that breaks the solution.
4. **Scaling, brute force:** timing on growing inputs estimates the brute-force reference as about quadratic.
5. **Scaling, candidate:** the sort-then-sweep solution comes out about linear (n or n log n).

![coach.py math generating a timed set and scoring sample answers](docs/tech-interview-coach/mental-math.png)

1. **Timed set:** a seeded set of questions; the answer key stays in the session file.
2. **Flexible answers:** `3/4` is accepted for "3/4 as a decimal" because answers are compared as exact fractions.
3. **Negative marking:** 6 right and 1 wrong at `--negative 1` gives 5 points; the blank answer costs nothing.
4. **By type:** accuracy per question type shows which kinds to drill.
5. **Misses:** each wrong answer is listed with the correct one.

![coach.py review adding, grading and scheduling cards over several days](docs/tech-interview-coach/review-queue.png)

1. **New card:** a weak spot starts in box 1 and is due the next day.
2. **Clean solve:** the card moves to box 2 and comes back in 3 days.
3. **Miss:** the card stays in box 1 and is due again the next day.
4. **Next box:** another clean solve moves it to box 3, due in 7 days (the waits are 1, 3, 7, 14 and 30 days).
5. **Summary:** active and retired counts and the next due date.

Reproduce: `python3 skills/tech-interview-coach/scripts/coach.py check|math|review ...` as shown in each image, with `TECH_INTERVIEW_HOME` pointed at a scratch folder.

## Install in the Claude app

1. Download the skill's zip (for example `prior-art-check.zip` or `tech-interview-coach.zip`) from the [latest release](https://github.com/RyGuy108/shanks-agentic-skills/releases/latest). Don't unzip it.
2. If you haven't already, turn on code execution: **Settings > Capabilities > Code execution and file creation** (called **Create and edit files** in newer layouts). On Team and Enterprise plans an admin must allow skills.
3. Open **Plugins** in the sidebar (or claude.ai/plugins), click **Add**, choose **Upload plugin**, and pick the zip. If your sidebar shows **Customize** instead, go to **Customize > Skills**, click **+**, **Create skill**, then **Upload a skill**.

Claude then uses the skill whenever a conversation calls for it. To build the zips yourself from a clone, run `scripts/build-zips.sh`; they land in `dist/`.

## Install in Claude Code

As a plugin, from this repository's marketplace:

```
/plugin marketplace add RyGuy108/shanks-agentic-skills
/plugin install prior-art-check@shanks-agentic-skills
/plugin install kdp-print-kit@shanks-agentic-skills
/plugin install tech-outreach@shanks-agentic-skills
/plugin install job-apply@shanks-agentic-skills
/plugin install tech-interview-coach@shanks-agentic-skills
```

Install only the ones you want. From the shell: `claude plugin marketplace add RyGuy108/shanks-agentic-skills`, then `claude plugin install <skill>@shanks-agentic-skills`. Pull later updates with `/plugin marketplace update shanks-agentic-skills`.

Or copy a skill folder into your personal skills directory, which every project sees:

```
git clone https://github.com/RyGuy108/shanks-agentic-skills
cp -R shanks-agentic-skills/skills/<skill> ~/.claude/skills/
```

Use `.claude/skills/` inside a project instead to share the skill with that project only.

## Install in other agents

The skill folder is the same everywhere; only where you put it changes. Codex, Gemini CLI, GitHub Copilot and OpenCode all read `~/.agents/skills/` (every project) and `.agents/skills/` in a project, so one copy there serves all four:

```
git clone https://github.com/RyGuy108/shanks-agentic-skills
mkdir -p ~/.agents/skills
cp -R shanks-agentic-skills/skills/<skill> ~/.agents/skills/
```

Each agent's own folders, from its docs:

| Agent | Personal folder | Project folder |
| :- | :- | :- |
| [OpenAI Codex](https://learn.chatgpt.com/docs/build-skills) | `~/.agents/skills/` | `.agents/skills/` (from the working folder up to the repo root) |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | `~/.gemini/skills/` or `~/.agents/skills/` | `.gemini/skills/` or `.agents/skills/` |
| [GitHub Copilot](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills) (cloud agent, code review, CLI, VS Code and JetBrains agent mode) | `~/.copilot/skills/` or `~/.agents/skills/` | `.github/skills/`, `.claude/skills/` or `.agents/skills/` |
| [OpenCode](https://opencode.ai/docs/skills/) | `~/.config/opencode/skills/`, `~/.claude/skills/` or `~/.agents/skills/` | `.opencode/skills/`, `.claude/skills/` or `.agents/skills/` |

Gemini CLI can also install straight from GitHub: `gemini skills install https://github.com/RyGuy108/shanks-agentic-skills.git --path skills/<skill>`.

### Any other agent

Point the agent at [AGENTS.md](AGENTS.md) (many agents read an `AGENTS.md` at the repo root on their own), or paste a skill's `SKILL.md` into its instructions. Each `SKILL.md` says when to use the skill and what to do; files it mentions (`scripts/`, `references/`, `assets/`) are relative to that skill's folder, and `<skill-dir>` in a command means that folder's path.

### Requirements

The scripts are plain Python and run the same under any agent. Each skill with scripts has a `requirements.txt`: kdp-print-kit needs `pip install -r requirements.txt`; job-apply, tech-outreach and tech-interview-coach use only the standard library (Python 3.10 or 3.11+). prior-art-check has no scripts. Skills that browse or search use whatever web search, browser or paper-search tool the agent has, and fall back to public sites.

## Adding a skill

1. Add `skills/<name>/SKILL.md`, with `name: <name>` in its front matter (lowercase letters, digits and hyphens; the folder name must match).
2. Add an entry for it to `.claude-plugin/marketplace.json`, with `"source": "./"`, `"strict": false` and `"skills": ["./skills/<name>"]`, so each skill installs as its own plugin.
3. Run `python3 scripts/validate_skills.py` (checks the Agent Skills rules and flags Claude-only paths), `claude plugin validate .` and `scripts/build-zips.sh`, then attach `dist/<name>.zip` to a new release. CI runs the first check on every push, along with each skill's tests.

## Tests

Each skill with scripts has tests. kdp-print-kit keeps its own in `skills/kdp-print-kit/tests` (`python -m pytest skills/kdp-print-kit/tests`). The others live in `tests/<skill>/`, outside the skill folders, so the installable zips stay small. They use only the standard library:

```
python3 -m unittest discover -s tests/job-apply -t tests/job-apply
python3 -m unittest discover -s tests/tech-outreach -t tests/tech-outreach
python3 -m unittest discover -s tests/tech-interview-coach -t tests/tech-interview-coach
```

job-apply's tests run against a fictional profile (`tests/job-apply/fixtures/jordan`) and a local mock careers site (`tests/job-apply/mock-site`).

## License

MIT. See [LICENSE](LICENSE).
