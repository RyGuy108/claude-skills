# Draft: who to contact and what to say

## Who

- **Small startup (under about 15 people):** the technical founder (CTO) for
  technical work; the CEO if there's no CTO or the role is a founding one.
- **Job post:** the hiring manager or team lead if named on the post or the
  company's page; otherwise the recruiter named on the post.
- **Open-source company:** the maintainer who filed or triaged the issue, plus
  the founder.

Take names and roles from the company's own page or the accelerator profile.
Tell the user to confirm on the person's profile that their headline still
names this company before sending; people move.

Use only routes the person lists publicly (rule 4 in `SKILL.md`). Never guess
an email address.

## Channel limits

| Channel | Limit | Notes |
|---|---|---|
| LinkedIn connection note, free account | 200 characters | About 5 personalized notes a month on a free account |
| LinkedIn connection note, Premium | 300 characters | |
| LinkedIn message (after they accept) | long | Put the repo link here if the note had no room |
| X direct message | 10,000 characters | Many founders only accept DMs from people they follow; offer LinkedIn as the backup |
| Email | aim for under 120 words | Subject under about 8 words, names the project |
| GitHub comment | n/a | Only about the code. Never pitch for a job in an issue or pull request |

These limits change. If the user says LinkedIn rejected a note, believe them
and shorten it. `outreach.py note check --channel linkedin` uses 200 by default;
pass `--channel linkedin-premium` for 300.

## What a note says

Four parts, in this order, in the user's voice:

1. Who they are, in a few words ("I'm a CS and math student at UT Austin").
2. What they built, concretely, tied to the company's problem ("I built a
   change detector that reads Lucebox's profile.json and flags real speed
   drops").
3. Proof: the repo or the pull request link, if there's room and it's public.
4. One ask: feedback, a short call, or whether they're hiring for a role. One
   question mark.

Rules:
- Specific over clever. Name their product and the actual problem.
- No "I hope this finds you well", "passionate", "leverage", "synergy", "pick
  your brain", "reaching out because". Nothing that could be sent to any company.
- No flattery and no exaggeration. Don't call a demo "production-ready".
- Follow the user's own writing preferences from the profile (for example, no
  dashes or exclamation marks).
- A link only to a repo or pull request that is public. If it's still private,
  say so to the user and leave the link out, or hold the note.
- Mention a job posting only if one exists; quote its title exactly.

## Check every draft

`outreach.py note check --channel CHANNEL --file note.txt` (or `--text`). Add
`--private-repo OWNER/REPO` for each repo still private; a link to one is an
error. Fix every error. Weigh the warnings.

## Handing it over

Give the user, per person: name, role, channel, the note, its length against the
limit, and what must happen first (make the repo public, confirm the profile).
They send it. Record it after they say they sent it:
`track set ID --stage sent --contact "NAME, ROLE" --channel CHANNEL` (sets the
follow-up date).
