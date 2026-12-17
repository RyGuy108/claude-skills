# Quant drills

For trading, quant research and quant developer roles. Trading firms' online
tests often start with speed math and probability where wrong answers cost
points (applicants report this for Optiver-style tests); final rounds add
probability puzzles and market-making games (see Jane Street's own interview page).

## quant math: timed mental math

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/coach.py math new --count 80 --minutes 8
# later, with the candidate's answers in a file or on stdin:
python3 ${CLAUDE_SKILL_DIR}/scripts/coach.py math score --answers workspace/math-answers.txt
```

- `new` prints only the questions and starts the timer; the key stays in the
  session file. Show the questions, and ask for answers as `n: answer` lines or
  one per line in order (blank or `-` to skip).
- Options: `--types add,sub,mul,div,decimal,percent,fraction`, `--negative 1`
  to make each wrong answer cost a point, `--seed` to repeat a set.
- `score` reports points, accuracy, time used and accuracy by type. Log it in
  the Quant log and compare with the last three sets. Add a card for any type
  under 80% accuracy ("Mental math: percentages").
- Tips worth teaching when a type is weak: multiply by splitting (37 × 8 = 30 × 8 + 7 × 8),
  percent as fractions (12.5% = 1/8), divide by building up multiples, and
  skip-then-return on hard items when there's negative marking.

Chat typing is slower than a test's keypad, so compare scores against the
candidate's own trend more than against the real cutoff.

## quant prob: probability and expected value

Give one question at a time, a time box (2-4 minutes), and ask for the answer
as an exact fraction where possible. Cover:
- Dice, coins and cards (conditional probability, complements, symmetry)
- Expected value and linearity of expectation (expected number of fixed points, of rolls until a six)
- Bayes (a test with a false-positive rate, which coin was picked)
- Geometric and negative binomial waiting times; simple Markov chains (gambler's ruin with small numbers)
- Betting decisions: "Would you pay $3 to play this game?", with the reasoning
- Order statistics and uniform variables (expected max of two uniforms)

Write new questions in these families rather than reusing famous ones word for
word. For negative-marking practice, run a set of 10 where a wrong answer costs
a point and a skip costs nothing, and discuss the skip decisions: answering is
worth it when the chance of being right is above the break-even point.

Verify every answer you give. When a question is computable, check it with a
quick script (exact fractions with `fractions.Fraction`, or a simulation) before
telling the candidate they're wrong.

## quant seq: sequences and brainteasers

- Number sequences: differences, ratios, interleaved sequences, squares and
  primes, Fibonacci-like rules. Ask for the next term within 60 seconds.
- Estimation (Fermi) questions, scored on structure and a sanity check, not the number.
- Short logic puzzles. Ask the candidate to talk through the approach; partial
  reasoning out loud scores better than a silent guess.

## quant market: market-making games

Run a simple game in turns:
1. Pick something with a knowable answer: the sum of three dice you'll roll,
   the number of letters in a hidden word, a quantity you can look up afterward.
2. Ask for a two-sided market ("bid at x, offer at y"). Trade against it: buy if
   the offer looks low, sell if the bid looks high, sometimes randomly.
3. Reveal information step by step (one die at a time) and ask for updated markets.
4. Track the candidate's position and profit; at the end, reveal and settle.

Score on the width of the market (tight enough to trade, wide enough to be
safe), whether the midpoint tracks the expected value, how quickly they update
on new information, and whether they manage the position they've built up.
