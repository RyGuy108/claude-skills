---
name: prior-art-check
description: Run before calling any computed math result new (a bound, exact value, sequence term, construction or design): searches every likely source, labels the claim, and lists paywalled papers to fetch.
---

# Prior-art check

Use this before any result goes into a README, PR, OEIS submission or report as "new", "first", "improved" or "record". It exists because past misses were not hidden: a Zenodo upload a week old, a credit inside a 1994 paper, and OEIS entries the terms could be derived from. Each was missed because nobody looked there.

## 1. Write down the exact claim

One line each: the object, the parameters, the value, and the comparison ("h(34) >= 81; best earlier set found has 80"). Collect every name the object goes by (synonyms, older names, notation such as OA(N; s^k; t), ROA, mixed-level array). Search with all of them.

## 2. Search every source, not the first that answers

Run these searches together. Record for each: the query, what came back, and the newest date seen.

1. **OEIS**: the sequence itself, its comments, b-file, links, formulas and cross-references, plus a search on the first 6 to 10 terms to find related sequences. Check whether the new terms follow from another entry (a sum, a symmetry quotient, a transform). If they do, the result is derivable, not new.
2. **arXiv** (an arXiv or alphaXiv search tool if you have one, otherwise web search): full-text and title searches with each name, last 5 years first, then older.
3. **Forward citations** (OpenAlex, Semantic Scholar or Google Scholar): find the key papers in the area, then list the papers that cite them, newest first. Most misses are in papers that cite the classic one.
4. **Zenodo, GitHub, Figshare, personal pages**: computational results often appear there before any paper. Search the object name plus "zenodo" and "github".
5. **The field's own tables and databases**, for example: House of Graphs, Brendan McKay's data, Radziszowski's "Small Ramsey Numbers" survey (latest revision), Sloane's and Kuhfeld's OA libraries, Aichholzer's point-set pages, Combinatorial Data, Hardin–Sloane spherical design tables, the Handbook of Combinatorial Designs.
6. **Old literature**: for pre-1995 results, search the classic authors' names with the object (OpenAlex, Google Scholar, MathSciNet or zbMATH where you have access). Credits to computer searches are often a single sentence inside a paper about something else.
7. **Independent recomputation** (Wolfram, a CAS or a short script): where cheap, confirm the small cases match the literature, so you know you are counting the same thing (watch for counting conventions: rooted vs unrooted, up to symmetry or not, divided by the coordination number).

Stop only when every source above was tried, and the last two or three queries in other words brought nothing new.

## 3. Read, don't skim

For every hit that might contain the result, read the table or theorem itself, not the abstract. Note the exact parameters it covers. A table that stops at a smaller size than yours is evidence for novelty; a table you couldn't open is not.

## 4. Label the claim

Use exactly one label, and put it in the README / PR text:

- **New as far as checked**: no earlier source found after step 2; list the sources searched and the best earlier value with its citation.
- **Improves known bound**: earlier best found and cited; state both values.
- **Independent reproduction**: the same value or object was already published or posted; cite it and its date.
- **Derivable from known work**: follows from an existing entry or theorem; cite it and say how.
- **Unverified**: a likely source could not be read (paywall, page down). Say which, and do not call it new until it is read.

Never write "first" or "new" without a label and the list of sources searched.

## 5. List what you couldn't open

End with a fetch list for the user (or their browser agent, or a library proxy), one entry per item, in this format so it can be pasted straight into a task file:

```
N. Authors, "Title", Journal Volume (Year) pages. DOI: ...
   Why: which claim it could affect.
   Look for: the exact table, theorem or parameter values to check.
```

Include web pages that blocked access (robots, login) the same way, with the URL and what to copy from them.

## 6. Record it

Append the claim, label, sources searched, best earlier value and open fetch items to the project's literature or notes file (for example a `literature.md` next to the result; create one if the project has none), so later sessions don't repeat the search and can update the label when a fetched paper comes back.
