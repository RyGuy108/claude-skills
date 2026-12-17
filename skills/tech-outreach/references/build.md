# Build: the project in the user's repo

## Start

1. Scaffold a new project:
   `outreach.py scaffold NAME --dest DIR --description "ONE LINE" --author "USER'S NAME"`
   This writes a standard-library Python package with a CLI, tests, a GitHub
   Actions workflow, a README skeleton, an MIT license and a .gitignore. For a
   browser extension, a TypeScript library or another stack, use the same
   layout ideas by hand: source, tests, CI, README, license.
2. Set the git author to the user (their name and their GitHub noreply address
   or the address they give), not to the AI agent. Don't add AI co-author trailers
   unless the user asks for them.
3. Create the repo under the user's account as **private**, unless the profile
   says new repos start public.

## While building

- Keep it small and finished, not big and half-done. One clear use, done well.
- Few dependencies; none if you can. Pin what you add.
- Tests for the core logic, run in CI on two Python versions (or the stack's
  equivalent). Green CI before you call it done.
- Sample data in `examples/`, clearly marked as made up. Never use real
  customer data or anything that looks like it was taken from the company.
- Work with the company's public interfaces: documented APIs, open file
  formats, their open-source code under its license. If you couldn't reach
  their live service from where you're working, say so in the README.
- Respect licenses. If you copy or adapt code, keep its license and credit it.

## README

The founder will spend a minute on it. In order:

1. One line: what it does.
2. Why: the problem it answers, in a sentence, with the public link (their
   issue, docs page or post).
3. Try it: install and one demo command, with sample output.
4. How it works: a short paragraph or list.
5. Limits: what wasn't tested and what it doesn't do.
6. License.

Don't write "built for COMPANY" in a way that implies they asked for it.
"Works with COMPANY's public API" is fine.

## Done means

- CI green on the default branch.
- The demo command works from a fresh clone.
- The tracker says `built`, with the repo link (`track set ID --stage built --repo URL`).
- You've told the user what to try on their own machine, and that the repo is
  private until they make it public.

## Pull requests in the user's own repo

If the user wants to review the build as a pull request, keep it one
normal-sized pull request with a short description. Merging is the user's call.
