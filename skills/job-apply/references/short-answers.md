# Short application answers

"Why do you want to work here?", "Tell us about a project you're proud of", "Describe a hard problem you solved." Each answer should sound like the owner talking about one real thing they did, tied to this company and role, in fewer words than the limit.

## Method

1. **Read the question for what it's really asking.** "Why us" wants evidence that the owner knows what the company does, plus a real reason. "A project you're proud of" wants one specific story with the owner's own part and the result. "A challenge" wants the problem, what the owner did, and what changed.
2. **Pick one story, maybe two.** Search the profile (`profile sources --grep <keyword>`) for the entry closest to the posting's main problem or stack. Prefer the one `hooks.md` says to lead with for this kind of role. One concrete story beats a survey of everything.
3. **Find the company link.** One specific thing from the posting or the company's own site: its product, users, a problem it names, a technical choice. Not its "mission" in general.
4. **Draft with citations** (`[[source-id]]` after each claim; see SKILL.md). Structure: the answer in the first sentence → the story with the owner's action and result → why it matters for this role → stop.
5. **Fit the limit.** Find it on the form (`maxlength`, "max N characters/words"). Aim for 70-90% of a character limit; with no limit, 80-150 words. Cut adjectives and throat-clearing before you cut specifics.
6. **Run the trace check** with `--posting`, `--company`, `--role` and the limit (`--max-chars` or `--max-words`), and use the clean text it writes. If it fails, fix the sentence, don't tweak citations to make it pass.
7. **Self-check before presenting**: re-read each sentence against its source. Would the owner recognise every claim as true and theirs? Is there anything only the posting says, phrased as the owner's experience?

## When the profile doesn't support an answer

If the question asks about something the profile doesn't show (a technology, management experience, a domain), don't stretch adjacent experience into a claim. Tell the owner what's missing, and offer:
- an honest answer built on the closest real experience ("I haven't run Kubernetes in production; I've containerised services with Docker and..."), or
- to add the experience to the profile if they do have it.

Motivation questions need a real reason. If neither `hooks.md` nor the profile gives one for this company, ask the owner rather than inventing enthusiasm.

## Style

- First person, plain words, active verbs. Numbers where the profile has them.
- Specific beats impressive. "Cut a coordinator's Saturday of scheduling to 45 minutes" beats "drove significant efficiency gains".
- No: "I am passionate about", "fast-paced environment", "I believe I would be a great fit", "leverage my skills", "team player", "hit the ground running", "I've always been fascinated", restating the question, or ending with "Thank you for considering my application".
- Don't repeat the cover letter's story in every answer; spread different proof points across the form.

## Example (fictional owner)

Question: *Why do you want to work at Lumen Health? (600 characters)*

Weak:
> I am passionate about healthcare and technology, and I believe Lumen Health's mission aligns with my values. As a hard-working team player with experience in backend development and Kafka, I would hit the ground running and make an immediate impact.

Why it fails: generic, an untrue Kafka claim echoed from the posting, no story, clichés.

Strong (draft with citations):
> Lumen is building same-day telehealth for rural clinics, and that's the kind of software I want to work on: tools for people outside tech who are short on time [[posting, hooks]]. At Fernwood Logistics I built a FastAPI service that predicted delivery arrivals and cut late-delivery complaints by 12% across 300 daily routes [[experience:fernwood/1]]. Getting a clinic's schedule right is the same kind of problem, with more at stake.

That's under 450 characters once the citations are stripped. It has one real story, one specific link to the company, and no claimed skill the profile lacks.
