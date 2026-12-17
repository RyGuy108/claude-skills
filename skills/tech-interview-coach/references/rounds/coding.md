# Coding rounds: pattern drills

## Patterns

Pick the pattern from the skill map's weakest "?" or 1-2 area, the company plan,
or the candidate's request. Rotate patterns; don't drill one for a whole week.

| Pattern | Signals in a problem | Starter problems (write your own variants) |
|---|---|---|
| Hashing | "count", "seen before", pairs that sum to a target | two-sum variants, group anagrams, first unique character |
| Two pointers | sorted input, pairs or triples, in-place | pair with target in a sorted array, remove duplicates, container with most water |
| Sliding window | longest or shortest contiguous run with a condition | longest substring without repeats, minimum window with all characters |
| Prefix sums | many range-sum queries, subarray sums equal to k | subarray sum equals k, range sum queries |
| Stack | matching, "next greater", undo | valid parentheses, next greater element, daily temperatures |
| Heap | top k, streaming median, merge k sorted | k closest points, merge k sorted lists, running median |
| Intervals | overlap, scheduling | merge intervals, meeting rooms, insert interval |
| Binary search | sorted or monotonic condition, "minimum that works" | search rotated array, capacity to ship in d days |
| Trees | recursion over structure, levels | max depth, level order, lowest common ancestor, validate BST |
| Graphs | grids, dependencies, shortest path | number of islands, course schedule, word ladder, Dijkstra on small graphs |
| Dynamic programming | "number of ways", "min cost", choices that overlap | climbing stairs variants, coin change, longest common subsequence, knapsack |
| Backtracking | all combinations, permutations, constraint search | subsets, permutations, n-queens (small) |
| Design | a class with operations and complexity limits | LRU cache, rate limiter, time-based key-value store |

Write fresh problems in the style of the pattern rather than pasting a known
problem verbatim, and never copy text from a question list into the state.
If research found reported questions, practice the reported pattern with a
variant, and say which reported question it mirrors.

## Running a drill

1. Give the prompt with one example and the constraints (input size, value ranges). Start the clock: 20-25 minutes for a medium, 35-40 for a hard.
2. Wait for clarifying questions. Answer them as an interviewer would; if they
   start coding without asking anything, let them, and note it.
3. Ask for the approach and its complexity before they code. If the approach is
   wrong, ask a question that exposes it ("What happens with [1, 1, 1]?") rather
   than correcting it.
4. While they code, stay quiet unless they ask or they're stuck for about 3 minutes.
5. When they say done, ask them to test it by walking through an example.
   Then run it (`references/code-checking.md`): visible cases, hidden cases,
   a stress test, and a scale check if they claimed a complexity.
6. Follow-up: one extension a real interviewer would ask (a stream instead of
   an array, memory limit, a second constraint).
7. Score with the coding rubric (`references/scoring.md`).

## Hint ladder

Give one rung per request (or after about 3 minutes stuck), and record the
highest rung used; past rung 2 adds a review card.

1. **Nudge:** a question about the input. "What do you notice about the array being sorted?"
2. **Direction:** name the pattern or data structure. "Could a hash map help you remember what you've seen?"
3. **Key step:** the one idea that unlocks it. "Store each value's index as you go, and check for target minus the current value."
4. **Outline:** pseudocode for the approach, without the code.
5. **Solution:** only when the candidate asks to stop, after the attempt. Explain it, then ask them to re-implement it from memory in the next session (add a card).

## Timed sets

For a speed set, give 2 easy problems in 25 minutes, or 1 easy and 1 medium in
45, run each when submitted, and score them together as an online-test-style round.
