# A pull request to the company's repo

A pull request is the strongest first contact: their team sees working code in
their own repo. It also reflects on the user for a long time, so it has to be
small, correct and in their style. A large, generic-looking change reads as
machine-made and gets closed.

## Before writing code

1. Read CONTRIBUTING, the code of conduct, the pull request template, the
   license, and any policy on AI-assisted contributions. Some projects ban them,
   some ask for a disclosure line, some ask contributors to confirm they wrote
   and understand the code. Tell the user exactly what the policy asks before
   going further; they decide whether to proceed.
2. Check the issue is still open, unassigned, and has no open pull request
   (`outreach.py issues rank`). If the guide asks contributors to comment first
   ("I'd like to take this"), draft that comment for the user to post.
3. Read the code around the change, the tests, and two or three recently merged
   pull requests to learn the commit format, test style and review norms.

## Writing the change

- Smallest change that closes the issue. No drive-by refactors, renames,
  reformatting or dependency bumps.
- Match their naming, comments, error messages and test style.
- Add or update tests the way they do.
- Run their linters and tests locally if you can, and say which ones you
  couldn't run (for example, GPU-only tests).
- Commit with their commit message format, authored by the user.

Then run `git diff BASE > change.diff` and
`outreach.py diff check --file change.diff`. It flags a diff that's too big,
touches too many files, has whitespace-only edits, lockfile or dependency
changes, debug leftovers, or no test changes. Fix what it flags or explain why
it's fine.

## Getting it to them

Each of these is the user's step, or needs their yes first:

1. **Fork.** Usually the user presses Fork on GitHub, keeping the repo's name.
2. **Push the branch to their fork.** Only after they say yes.
3. **Open the pull request.** The user opens it from their fork (GitHub shows a
   "Compare & pull request" button), or you open it only on their explicit yes.
   Write the title and description for them to paste: follow the template if
   there is one; otherwise a short "Before / After / How" with what was and
   wasn't tested. No marketing words.
4. **Reviews.** When a bot or maintainer leaves comments, fix the valid ones in
   new commits on the same branch and draft short replies for the user to post.
   Don't argue in their name.

Record it: `track set ID --pr URL --stage public`.
