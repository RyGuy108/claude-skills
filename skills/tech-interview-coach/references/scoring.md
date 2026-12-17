# Scoring

Every round ends the same way:

1. **Self-assessment first.** "How do you think that went? What would you change?"
   Then give your own read. Don't echo theirs; if you disagree, say why with evidence.
2. **Scorecard** with the rubric for that round, each dimension 1-5, plus a
   hire signal (Strong hire / Hire / Mixed / No hire) and your confidence
   (High / Medium / Low). Say what band you're scoring against (intern, new grad, early career).
3. **What worked**, then **the one change that matters most**, then up to two more.
4. **Review cards** for every miss (`references/review.md`).
5. **Next step**: one recommended command and one or two alternatives.

Record the self-assessment gap: if the candidate's own average differs from
yours by more than 0.5, note "over" or "under" in the Round log. A pattern of
over-rating is itself something to coach.

## Rubrics by round

Score each dimension 1-5. Anchors: 1 missing, 2 weak, 3 acceptable with gaps,
4 strong with minor issues, 5 what a strong hire at this level does.

### Coding (drills, online tests, practical, AI-assisted)
| Dimension | 5 looks like |
|---|---|
| Problem understanding | Restates the problem, asks about input size, edge cases and output format before coding; works one example by hand |
| Approach | Names a brute force and its cost, then a better approach with a reason; picks data structures on purpose |
| Correctness | Passes all visible and hidden cases when run; the stress test finds nothing |
| Code quality | Readable names, small helpers where they help, no dead code; easy to extend at the next stage |
| Complexity | States time and space correctly, and the scale check agrees |
| Communication | Thinks aloud, checks in at decision points, explains trade-offs without being asked |
| Testing | Walks through their own cases, including edge cases, before saying "done" |

Correctness comes from running the code. If it couldn't be run, cap your
confidence at Medium and say so.

### Debugging
| Dimension | 5 looks like |
|---|---|
| Orientation | Reads the README and failing tests first, maps the modules before editing |
| Hypotheses | States a cause before changing code, and confirms it with a run, print or REPL check |
| Fix quality | Smallest fix for the cause, not the symptom; no unrelated rewrites |
| Coverage | Finds every bug, groups failures by cause, notices order-dependent failures |
| Communication | Narrates what they expect, what they saw, and what that rules out |

### Practical (multi-part)
Coding rubric plus:
| Dimension | 5 looks like |
|---|---|
| Progress | Reaches the later stages in time without skipping the earlier tests |
| Extensibility | Earlier design survives new requirements, or the rewrite is chosen on purpose and explained |
| Clarifying | Asks the questions a teammate would ask about the spec |

### AI-assisted coding
Coding rubric plus:
| Dimension | 5 looks like |
|---|---|
| Use of the assistant | Gives it a clear, scoped prompt; uses it for boilerplate and lookups, not for the core reasoning |
| Verification | Reads and tests every suggestion; catches the planted mistake |
| Ownership | Can explain every line and its complexity without the assistant |

### Learning round
| Dimension | 5 looks like |
|---|---|
| Uptake | Asks questions that check understanding, restates the concept in their own words |
| Application | Applies it correctly to the first problem and adapts it to the twist |
| Coachability | Uses hints well and doesn't repeat a corrected mistake |

### Decomposition
| Dimension | 5 looks like |
|---|---|
| Scoping | Pins down users, goals and constraints before solving |
| Structure | Breaks the problem into parts with clear interfaces and an order to build them |
| Prioritization | Picks what to do first and says what to cut |
| Data and edge cases | Names the data needed, where it comes from, and what goes wrong |
| Communication | Draws or lists the structure so the interviewer can follow; adjusts to pushback |

### System design
| Dimension | 5 looks like |
|---|---|
| Requirements | Functional and non-functional requirements, with rough numbers (users, QPS, storage) |
| High-level design | Clear components and data flow; API and data model sketched |
| Deep dive | Goes deep on the hardest part (consistency, hot keys, fan-out) when asked |
| Trade-offs | Names alternatives and why this one; knows what breaks first at 10x |
| Communication | Drives the conversation, checks in, manages time |

Scale expectations to level: an intern isn't expected to design sharding from
memory, but should reason clearly about one bottleneck.

### Quant
| Drill | Score from |
|---|---|
| Mental math | Points (with negative marking if used), accuracy, time used; compare with their last three sets |
| Probability and EV | Correct answers, method (sets up the sample space or expectation cleanly), sanity checks, and when to skip under negative marking |
| Sequences and brainteasers | Correct answer, speed, and whether the reasoning is stated clearly |
| Market making | Width and placement of quotes, updating on information, position and risk awareness, speed |

### Behavioral, screens and product sense
Use the five dimensions in `references/behavioral/rubrics.md` (Substance,
Structure, Relevance, Credibility, Differentiation). For product sense, also
score User insight, Prioritization and Metrics.

## progress

Every three sessions or when asked:
- Trend per round type and per skill-map area, from the Round log and Quant log.
- Self-assessment accuracy (over, under, accurate).
- Review queue: cards added, retired, and the areas that keep coming back.
- Real interview outcomes against practice scores: if practice says "Hire" and
  real rounds say no, the practice is too easy; make it harder.
- One question for the candidate: "Is this working? What would you change?"
  Record the answer in Coaching notes and adjust.
