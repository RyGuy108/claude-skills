# Follow-up and replies

## Follow-ups

`outreach.py track due` lists targets the user marked `sent` whose follow-up
date has passed (five working days after sending by default) and that haven't
had a follow-up yet.

- **One follow-up, then stop.** A second unanswered note becomes pressure.
- The follow-up adds something new: a fix after their bot's review, a second
  feature, the repo now public, a short demo GIF. Not "just bumping this".
- Same channel as the first note, or the other public channel if the first one
  may not have been seen (a connection request still pending).
- Draft it, run `note check`, hand it over. After the user sends it:
  `track set ID --followed-up`.

If there's no reply after the follow-up, mark it `closed` and move on. The
project stays in the user's portfolio either way.

## When someone replies

Help the user answer within a day, in their voice. Common replies:

- **"Thanks, looks cool."** Thank them, ask one concrete question about their
  roadmap or whether they'd take a small pull request, and if relevant whether
  they're hiring interns.
- **"Let's chat."** Offer two or three times from the user's calendar if they
  share it. Prep: the project's design choices, its limits, what you'd build
  next for them, and questions for the founder. The `tech-interview-coach`
  skill can run a mock if it's installed.
- **"Apply here."** Help apply through the link (the `job-apply` skill if
  installed) and mention the project and the conversation.
- **"Not hiring."** Thank them and ask if you can stay in touch or whether
  they'd welcome contributions anyway.

Record each step: `track set ID --stage replied` (or `call`, `closed`) with
`--notes`.
