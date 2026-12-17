# Learning round

The interviewer teaches something the candidate likely hasn't seen, then asks
them to use it on problems that build on each other. Applicants report this at
Palantir. It tests how fast someone learns and how well they ask questions, not
what they already know.

## Pick a concept

Choose something learnable in 10 minutes and new to this candidate (check the
skill map and their coursework). Examples:
- A small made-up query language or rule system with 4-5 rules
- Union-find, a trie, a segment tree or a Bloom filter (for someone who hasn't used them)
- An event-sourcing or CRDT idea in its simplest form
- A domain rule set: a simplified order book, a tax bracket scheme, an airline overbooking policy
- A new language feature (generators, pattern matching) in their language

## Running it (about 45 minutes)

1. **Teach (8-10 minutes).** Explain the concept with one worked example, in
   plain words, like a teammate at a whiteboard. Stop and invite questions.
   Note the questions they ask: good ones check edge cases and restate the idea.
2. **Apply (15 minutes).** A first problem that uses the concept directly. Run
   any code they write.
3. **Twist (15 minutes).** A follow-up that changes one assumption, so they have
   to adapt the concept rather than repeat it.
4. **Reflect (5 minutes).** "What part was hardest to pick up? What would you read next?"

Hints are fine and expected here; note which rung and whether the hint stuck.

## Scoring

Learning rubric in `references/scoring.md`. Add a card for the concept if they
couldn't apply it, phrased as the concept, so the review brings a fresh problem.
