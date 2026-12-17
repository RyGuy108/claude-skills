# claude-skills

Skills for Claude by Ryan Shankar. Each skill is a folder under `skills/` with a `SKILL.md`, and works in the Claude app (claude.ai, desktop and mobile) and in Claude Code.

## Skills

| Skill | What it does |
| :- | :- |
| [prior-art-check](skills/prior-art-check/SKILL.md) | Run before calling a computed math result (a bound, exact value, sequence term, construction or design) new. It searches every likely source (OEIS, arXiv, forward citations, Zenodo and GitHub, the field's own tables, old literature), reads the tables themselves, labels the claim with one of five labels, and ends with a list of paywalled papers to fetch. |
| [kdp-print-kit](skills/kdp-print-kit/SKILL.md) | Builds and checks Amazon KDP print files. It works out cover size and spine width for any KDP trim, page count and paper, builds a 300 DPI wraparound cover PDF (or a template with guides for Canva and similar tools), makes a Kindle ebook cover, and preflights cover and interior PDFs for the problems KDP rejects files for. Needs Python packages: `pip install -r requirements.txt` in the skill folder. |

### Claim labels used by prior-art-check

- **New as far as checked**: no earlier source found; lists the sources searched and the best earlier value.
- **Improves known bound**: cites the earlier best and gives both values.
- **Independent reproduction**: the same value or object was already published or posted; cites it with its date.
- **Derivable from known work**: follows from an existing entry or theorem; cites it and says how.
- **Unverified**: a likely source couldn't be read; says which, and makes no novelty claim until it is.

### kdp-print-kit

![Sample KDP cover with guides](docs/kdp-print-kit-sample-preview.png)

A sample 8.5 x 11 in, 120-page cover built by the kit, shown with its guides (bleed, trim, safe area, spine folds, barcode box). Every KDP number lives in `skills/kdp-print-kit/specs.json` with the help page it came from. Four values aren't confirmed on KDP's own pages: the hardcover wrap, board and spine allowances (third-party figures; read hardcover sizes from KDP's cover calculator), the barcode box offset, the standard color spine thickness, and whether spine text needs at least 79 or more than 79 pages. Run the tests with `python -m pytest skills/kdp-print-kit/tests`.

## Install in the Claude app

1. Download the skill's zip (`prior-art-check.zip` or `kdp-print-kit.zip`) from the [latest release](https://github.com/RyGuy108/claude-skills/releases/latest). Don't unzip it.
2. If you haven't already, turn on code execution: **Settings > Capabilities > Code execution and file creation** (called **Create and edit files** in newer layouts). On Team and Enterprise plans an admin must allow skills.
3. Open **Plugins** in the sidebar (or claude.ai/plugins), click **Add**, choose **Upload plugin**, and pick the zip. If your sidebar shows **Customize** instead, go to **Customize > Skills**, click **+**, **Create skill**, then **Upload a skill**.

Claude then uses the skill whenever a conversation calls for it. To build the zips yourself from a clone, run `scripts/build-zips.sh`; they land in `dist/`.

## Install in Claude Code

As a plugin, from this repository's marketplace:

```
/plugin marketplace add RyGuy108/claude-skills
/plugin install prior-art-check@ryguy108-skills
/plugin install kdp-print-kit@ryguy108-skills
```

Or from the shell: `claude plugin marketplace add RyGuy108/claude-skills`, then `claude plugin install prior-art-check@ryguy108-skills`. Pull later updates with `/plugin marketplace update ryguy108-skills`.

Or copy the skill folder into your personal skills directory, which every project sees:

```
git clone https://github.com/RyGuy108/claude-skills
cp -R claude-skills/skills/prior-art-check ~/.claude/skills/
cp -R claude-skills/skills/kdp-print-kit ~/.claude/skills/
```

Use `.claude/skills/` inside a project instead to share the skill with that project only.

## Adding a skill

1. Add `skills/<name>/SKILL.md`, with `name: <name>` in its front matter (lowercase letters, digits and hyphens; the folder name must match).
2. Add an entry for it to `.claude-plugin/marketplace.json`, with `"source": "./"`, `"strict": false` and `"skills": ["./skills/<name>"]`, so each skill installs as its own plugin.
3. Run `claude plugin validate .` and `scripts/build-zips.sh`, then attach `dist/<name>.zip` to a new release.

## License

MIT. See [LICENSE](LICENSE).
