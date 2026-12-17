# Project deep-dive

Interviewers pick a resume project and keep asking "why" until they find the
edge of what the candidate knows. The goal is that every claim on the resume
holds up for three follow-ups.

## Running it (about 30 minutes)

1. Pick a project from Resume signals in `coach_state.md`, or the one the
   candidate names. Ask for a two-minute overview.
2. Drill down, one question at a time:
   - **Their part:** "What did you build yourself? What did teammates build?"
   - **Decisions:** "Why that database / framework / model? What else did you consider?"
   - **Numbers:** "How did you measure that 40% improvement? Against what baseline?"
   - **Hard parts:** "What was the hardest bug? How did you find it?"
   - **Scale and failure:** "What happens with 100x the data? What breaks first?"
   - **Hindsight:** "What would you change if you started again?"
3. When an answer is vague, ask for the specific: a function, a query, a number,
   a date. When they don't know, see whether they say so plainly; that's a
   strength, and bluffing is a red flag interviewers notice.

## After

Score with the behavioral rubric (`references/behavioral/rubrics.md`) with
Substance and Credibility weighted most. List every claim that didn't hold up
for three follow-ups, and agree with the candidate on a fix: learn the detail,
or soften the resume line. Never suggest adding something that isn't true.
Add a card per weak claim (kind `behavioral`, title "Deep-dive: <project> <claim>").
