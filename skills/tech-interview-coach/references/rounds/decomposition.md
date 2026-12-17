# Decomposition

A vague, often made-up problem, solved by talking and structuring rather than
coding. Applicants report it at Palantir and for forward deployed engineer
roles: "A hospital network wants to cut ER wait times. Where do you start?"

## Prompts

Write a fresh prompt each time. Good prompts have a real user, a fuzzy goal,
messy data, and no single right answer. Examples to vary from:
- A city wants to schedule snowplows better during storms.
- A food bank network keeps running out of some items while others expire.
- An airline's crews keep timing out on delayed flights.
- A school district wants to know which students might need tutoring early.
- A wildlife agency gets thousands of trail-camera photos a day and can't review them.

## Running it (about 45 minutes)

1. Give the one-line prompt and nothing else. Wait.
2. Answer questions with realistic, slightly incomplete information. If they
   don't ask about users, goals or constraints within 5 minutes, ask "Who is
   this for?" and note it.
3. Push on their structure: "Which part would you build first, and why?",
   "What data do you need and who owns it?", "What goes wrong in the first week?"
4. Halfway through, change a constraint ("the data you wanted doesn't exist",
   "you have two weeks, not six months") and see how they adapt.
5. Close with: "Summarize your plan in one minute."

Encourage them to write a short outline or a box diagram as they go; it's what
strong candidates do on a whiteboard.

## Scoring

Decomposition rubric in `references/scoring.md`. Add cards for a missing step
type (never asked about users, never prioritized), phrased so review gives a
new prompt that exercises the same step.
