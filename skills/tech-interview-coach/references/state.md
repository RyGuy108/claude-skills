# Saved state

The candidate's progress lives in a private folder outside the skill, so plugin
updates never touch it:

- `coach_state.md`: profile, skill map, tracker, company plans, story bank, logs, current focus
- `review.json`: the spaced review queue (managed by `coach.py review`, don't hand-edit)
- `workspace/`: scratch space for exercises, test files and math sessions (not exported)

Location: `--home`, else `$TECH_INTERVIEW_HOME`, else `~/.tech-interview-coach`.

## Session start

1. `coach.py state status`. If the folder doesn't exist and the candidate is
   new, run `kickoff`. If they have an export zip (see below), `state import --file <zip>`.
2. Read `coach_state.md` and `coach.py review summary`.
3. Check the Interview timeline and the tracker for dates that have passed. Ask
   what happened ("Your Stripe onsite was on the 9th. How did it go?") before
   recommending anything, and log the answer.
4. Greet in one line with where things stand and the single best next move
   (order in `SKILL.md`, How a session runs). Don't re-run kickoff.

## Where the state can live

- **Claude Code, Codex, or any environment with a persistent disk:**
  the default folder just works.
- **claude.ai, ChatGPT or another sandbox that resets between chats:** the folder is
  gone next time. At the end of each session run
  `coach.py state export --file <outputs folder>/tech-interview-coach-state.zip`
  and give the candidate the file. Next session, ask them to attach it and run
  `state import`. Say this once at kickoff, plainly, so they aren't surprised.

## Kickoff

Ask one question at a time, and stop early if the candidate wants to jump into practice.

1. Target roles and level (intern, new grad, early career), and any companies already in play.
2. Nearest real date: an online test due date or interview date. Set Prep mode:
   triage under 3 days (only the next round's highest-yield prep), focused under
   3 weeks, full otherwise.
3. Strongest language for interviews, and weekly practice time.
4. Resume (pasted or attached). Pull out: the 2-3 signals a reviewer sees first,
   the likely probes (gaps, a thin project, a claim that will be tested), and the
   projects that are ready for a deep-dive.
5. Biggest concern, and feedback directness 1-5 (default 4 for students; explain the scale in one line).
6. Fill the Skill map with "?" everywhere. Levels change only from real
   attempts in this skill or reported real interviews, never from self-rating alone.
7. Propose the first two steps, usually `research` for the nearest company and
   one diagnostic drill in their weakest-sounding area.

Never invent experience for the candidate. If the resume is thin, say what kind
of project or story would strengthen it and move on.

## When to save

Write `coach_state.md` silently after every completed round, story change,
research lookup, plan, tracker change and real-interview log. Confirm the save
only at the end of the session ("Saved. Next time we'll start with ...").

What to write after a round:
- A Round log row: date, round, company or style, result, scores, cards added.
- Skill map: move a level only with evidence, and note the date and round.
- Review cards for every miss (`references/review.md`).
- One to three Coaching notes bullets if the session revealed something that
  changes how to coach (freezes when silent, rushes into code, strong at math under time).

Keep `coach_state.md` readable: when a log table passes about 20 rows, fold the
older rows into a two-line summary at the top of that section.
