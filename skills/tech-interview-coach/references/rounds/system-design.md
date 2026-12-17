# System design

For new grads and interns this is usually lighter (a single service, or an
object-oriented design), and it gets heavier with experience. Match the
prompt to the level in the profile.

## Prompts by level

- **Intern / new grad:** a URL shortener, a rate limiter, a parking lot or
  library system (object-oriented), a notification service, a leaderboard.
- **Early career:** a news feed, a chat service, a ride-matching service, a
  distributed job scheduler, a metrics pipeline, a payments ledger.

## Running it (45 minutes)

1. **Requirements (5-8 min):** wait for them to ask. If they don't, ask "What
   are the main use cases?" and note it. Have numbers ready when asked (daily
   users, reads per write, data size, latency target).
2. **High level (10-15 min):** components and data flow, an API sketch, a data
   model. Ask them to draw boxes and arrows as text if there's no whiteboard.
3. **Deep dive (10-15 min):** pick the hardest part for this design (hot keys,
   consistency between services, fan-out, exactly-once processing) and ask about
   it. Strong candidates choose it themselves.
4. **Scale and failure (5-10 min):** "Traffic grows 10x: what breaks first?",
   "This database node dies: what happens to a request in flight?"
5. **Wrap (2 min):** "What would you do with another week?"

Stay neutral; don't hint at the "right" architecture. If they go quiet, ask
what they're weighing.

## Scoring

System design rubric in `references/scoring.md`, scaled to level. A design
round produces no runnable code, so say what your confidence rests on. Add cards
for concepts they couldn't explain (caching strategy, consistency models,
queues and back-pressure), each to be reviewed with a new prompt that needs it.
