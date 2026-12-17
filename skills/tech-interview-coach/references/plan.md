# Company plans and the tracker

## plan <company>

A plan turns research into practice, in the order the company runs its rounds.

1. Use research from the last 30 days if `coach_state.md` has it; otherwise run
   `research` first. A plan without research is labeled "general for this role type".
2. For each round, in order, write one line: the round, what it tests, the
   command that practices it, and how many sessions it needs given the skill map
   and the days left. Rounds where the skill map is "?" get a diagnostic first.
3. Put the highest-yield work first: the next round the candidate will face,
   then rounds where the skill map is weakest, then everything else.
4. Fit it to Prep mode:
   - **Triage (under 3 days):** only the next round. One mock, one focused
     drill on the most reported question types, a review of due cards, and a
     plan for the day before (sleep, setup, a light warm-up). Nothing new and hard.
   - **Focused (under 3 weeks):** every round once as a mock, with the weakest
     round twice, plus daily review cards.
   - **Full:** pattern coverage first, then company-style mocks in the last two weeks.
5. Save the plan under Company plans in `coach_state.md` and set the tracker's
   Next step.

## Round types by role (general fallback when research is thin)

| Role | Common rounds |
|---|---|
| SWE intern / new grad | Online test (coding, sometimes work-style or simulation sections), recruiter call, 1-3 coding rounds, behavioral or hiring manager round |
| SWE at payments/infra companies | Practical integration coding, debugging an unfamiliar codebase, system design (new grad: light), behavioral |
| Forward deployed / solutions engineer | Learning round, decomposition, coding, customer-style behavioral, hiring manager |
| Quant trader / researcher | Mental math and sequences test, probability and expected value, market-making or betting games, coding (researchers), behavioral |
| Quant developer | Coding (often C++ or Python), systems and performance questions, probability basics |
| Technical PM / APM | Product sense, metrics and prioritization, technical understanding, behavioral, sometimes a take-home |

## tracker

The Application tracker table in `coach_state.md` is the source of truth.

- Add a row when the candidate mentions an application; ask only for what's
  missing (role, stage, next date).
- Stages: researching, applied, online test, screen, interviews, final, offer,
  rejected, withdrawn.
- When shown, sort by the nearest date first, and flag anything due in the next
  3 days. Online tests often have a deadline a few days after the invite; ask for it.
- After a real interview, `log` updates the row (see `references/wrap-up.md`).
