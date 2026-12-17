# Saved state

The user's outreach lives in a private folder outside the skill, so plugin
updates never touch it:

- `profile.md`: who they are, skills, projects, filters, channels, writing style
- `targets.json`: the tracker (managed by `outreach.py track`, don't hand-edit)
- `workspace/`: scratch space for job posts, issue lists and diffs (not exported)

Location: `--home`, else `$TECH_OUTREACH_HOME`, else `~/.tech-outreach`.

## Session start

1. `outreach.py state status`. If there's no folder: `state init`, then `setup`.
   If the user has an export zip: `state import --file ZIP`.
2. Read `profile.md`, then `outreach.py track due` and `track list`.
3. Greet in one line: follow-ups due, then the target furthest along, then the
   best next move.

## Stages

`found` → `researched` → `idea-picked` → `building` → `built` → `public` →
`drafted` → `sent` → `replied` → `call` → `closed`

Move a target with `track set ID --stage STAGE`. `sent` sets `sent_on` (today
unless `--date`) and `follow_up_on` five working days later. `public` means the
repo is public or the pull request is open, so a note can link it.

## Commands

```
outreach.py track add --company NAME [--role TITLE] [--source company|jd|find] [--url URL] [--notes TEXT]
outreach.py track set ID [--stage S] [--repo URL] [--pr URL] [--contact "NAME, ROLE"] [--channel C] [--date YYYY-MM-DD] [--followed-up] [--notes TEXT]
outreach.py track list [--stage S]
outreach.py track due [--today YYYY-MM-DD]
outreach.py track export --csv FILE
```

The CSV opens in Excel or Google Sheets if the user wants their own copy.

## Where the state can live

- **Claude Code, Codex, or anything with a persistent disk:** the default folder
  just works. Codex's default sandbox only writes inside the working folder, so
  writing `~/.tech-outreach` needs the user's approval there. If they'd rather
  not approve it, put `--home .tech-outreach` before the subcommand (or set
  `TECH_OUTREACH_HOME`) to keep the state in the working folder, and add that
  folder to its `.gitignore`.
- **claude.ai, ChatGPT or another sandbox that resets between chats:** at the
  end of a session run `outreach.py state export --file OUTPUTS/tech-outreach-state.zip`
  and give the user the file. Next time they attach it and you run
  `state import`. Say this once at setup.
