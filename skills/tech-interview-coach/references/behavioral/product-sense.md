# Product sense (technical PM and APM roles)

## Question types

| Type | Example (write fresh variants) | What a strong answer does |
|---|---|---|
| Product design | "Design a product for students to find study partners." | Picks a user segment and their main pain, generates options, chooses one with a reason, defines a first version |
| Improvement | "How would you improve a campus dining app?" | Clarifies the goal, finds the biggest friction from user evidence, proposes and prioritizes changes |
| Metrics | "Daily active users dropped 10% this week. What do you do?" | Checks the data first (tracking, seasonality, a release), segments, forms hypotheses, decides what to check next |
| Success metrics | "How would you measure the success of a new comments feature?" | One north-star metric, two or three supporting ones, and a guardrail metric that catches harm |
| Prioritization | "You have five feature requests and one engineer. What do you build?" | A clear framework (impact, effort, confidence), a decision, and what they'd say to the people whose request lost |
| Technical | "How does a feed decide what to show you?" | Explains at the right depth for a PM, names trade-offs, knows when to bring in engineers |

## Running it (about 30-40 minutes per question)

1. Give the prompt. Wait for clarifying questions (goal, users, platform, constraints).
2. Let them drive. Interrupt only to keep time or to push: "Why that segment
   and not another?", "How would you know you were wrong?"
3. Ask for a two-sentence summary at the end.

Score with the behavioral rubric dimensions plus User insight, Prioritization
and Metrics (`references/scoring.md`). Add cards for weak steps (no clear user,
no success metric, no prioritization reason).
