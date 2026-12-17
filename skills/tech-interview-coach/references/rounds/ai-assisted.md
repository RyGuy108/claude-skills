# AI-assisted coding

Some companies now let candidates use an AI assistant during a coding round
(applicants describe Meta's version: a multi-file codebase, an AI chat in the
editor, failing tests to fix first, then a feature to build, with complexity
questions at the end). The assistant is allowed; outsourcing the thinking is not.

## Setup

Use a bundled exercise (`debug-shop`, or `practical-event-replay` at stage 2-3)
or generate a small multi-file codebase as in `references/rounds/debugging.md`.

You play two roles, clearly labeled:
- **Interviewer:** gives the task, keeps time, asks follow-ups.
- **Assistant:** answers the candidate's prompts like an in-editor AI. It's
  helpful but imperfect: answer what was asked, keep answers short, and in about
  one of three code suggestions include one realistic mistake (a boundary off by
  one, a missed edge case, a slower approach than needed, a call to a function
  that doesn't exist in this codebase). Note each planted mistake privately.

Start every assistant message with "Assistant:" and every interviewer message
with "Interviewer:", so the candidate always knows who's talking.

## Running it (about 45-60 minutes)

1. Part 1: get the failing tests to pass. Part 2: implement a small feature with
   its own tests. Part 3: complexity and design questions, no assistant.
2. Watch how they prompt: scoped and specific ("write a function that ... given
   ...") beats "fix my code".
3. When they accept a suggestion, ask what it does. If they accept a planted
   mistake without testing it, let the tests catch it, then ask what they'd do differently.
4. Run their code against the tests after each part (`references/code-checking.md`).

## Scoring

Coding rubric plus the AI-assisted dimensions in `references/scoring.md`. Report
which planted mistakes they caught and how (reading, testing, or not at all).
