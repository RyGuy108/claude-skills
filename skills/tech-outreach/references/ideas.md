# Ideas: picking what to build

A good idea is small, real and specific. The founder should read one line and
think "we've been meaning to do that".

## What makes a good idea

- **Tied to evidence.** It answers a problem from the research: an open issue,
  a founder's post, a user complaint, a gap against a competitor. Name the
  evidence.
- **Buildable in one to three days** by this user, with public information
  only. No access to the company's internals, private APIs or customer data.
- **Useful on its own.** It runs, has a demo with sample data, and someone at
  the company could try it in five minutes.
- **Shows the right skills.** For a job post, at least two of the must-haves.
  For a startup, the skills its next hire would need.
- **Stretches the user, but honestly.** It doesn't have to match their resume
  exactly. It does have to be something they can explain line by line on a call.

Leave out ideas that need the company's private data, copy their product,
scrape sites against their terms, or touch anything regulated (payments, health
records, credit) beyond sample data.

## Where it lives

- **The user's own repo** (default): a tool, extension, CLI, library or demo
  that works with the company's public API, file formats or product. Starts
  private; the user makes it public before sending.
- **A pull request to the company's repo:** only for open-source companies, for
  an issue nobody has claimed, and only if their guide welcomes outside
  contributions. Keep it small (`references/upstream-pr.md`). The full version
  of the idea can still live in the user's repo.
- **Both:** a small upstream fix plus a bigger tool in the user's repo that
  builds on it.

## Overlap

When researching several companies, look for one project that serves two of
them with small changes: the same core (a change detector, a matcher, an eval
harness) with an adapter or example per company. Say which parts are shared and
which differ. It halves the build time and gives each note something specific.

## How to present

2 to 4 ideas per company, numbered, your pick first:

1. **Name:** what it does in one line. Evidence it answers. Where it lives. Size.

Then one line on any overlap. Ask which to build. Don't start building until
the user picks, unless they've said "build them all".
