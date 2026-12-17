#!/usr/bin/env python3
"""A local mock careers site for exercising the job-apply skill end to end.

"Mockco" is fictional. The site has a two-page job listing, posting pages
with JSON-LD datePosted, and an application form shaped like a Greenhouse
form. Dates are computed relative to --today so the 7-day filter always has
recent, stale and undated postings to sort. Submissions are appended to
--record as JSON lines, which is how a test proves nothing was submitted
before approval and what was submitted after.

    python3 tests/mock-site/serve.py --port 8765 --record /tmp/mock-submissions.jsonl
"""
from __future__ import annotations

import argparse
import email.parser
import email.policy
import html
import json
import threading
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

# id, title, location, listing label (None = no date shown), exact age in days for JSON-LD (None = absent), page
JOBS = [
    (101, "Backend Engineer", "Portland, OR or Remote", "Posted 2 days ago", 2, 1),
    (102, "Data Engineer", "Remote (US)", "Posted 5 days ago", 5, 1),
    (103, "Senior Platform Engineer", "Seattle, WA", "Posted 12 days ago", 12, 1),
    (104, "Support Engineer", "Portland, OR", None, None, 1),
    (105, "Frontend Engineer", "Remote (US)", "Posted 1 week ago", 8, 1),
    (106, "Software Engineer, Infrastructure", "Portland, OR", "Posted 6 days ago", 6, 2),
    (107, "Machine Learning Engineer", "San Francisco, CA", "Posted 30+ days ago", 45, 2),
]

DESCRIPTION = """
<p>Mockco builds routing and scheduling software for regional food banks and the volunteers who keep them running.
Our platform plans 2,500 pickups a week across 60 partner pantries.</p>
<h2>What you'll do</h2>
<ul><li>Build and run Python services that schedule pickups and volunteers</li>
<li>Own PostgreSQL schemas and the queries behind our dispatch dashboards</li>
<li>Move batch jobs onto reliable, observable pipelines</li></ul>
<h2>What we're looking for</h2>
<ul><li>Experience with Python and PostgreSQL in production</li>
<li>Experience with Kafka or another event-streaming system</li>
<li>Nice to have: Kubernetes</li></ul>
"""

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{title}</title>
<style>body{{font:16px/1.5 system-ui;max-width:760px;margin:2rem auto;padding:0 1rem}}
.banner{{background:#fff3cd;padding:.5rem 1rem;border-radius:6px}} label{{display:block;margin-top:1rem;font-weight:600}}
input[type=text],input[type=email],input[type=tel],select,textarea{{width:100%;padding:.4rem;font:inherit}}
li.job{{margin:.75rem 0}} .meta{{color:#555}} fieldset{{margin-top:1.5rem}}</style>{head}</head>
<body><p class="banner">Local mock site for testing. Mockco is not a real company.</p>{body}</body></html>"""


def jsonld(job_id: int, title: str, location: str, age, today: date) -> str:
    if age is None:
        return ""
    data = {"@context": "https://schema.org", "@type": "JobPosting", "title": title,
            "datePosted": (today - timedelta(days=age)).isoformat(),
            "hiringOrganization": {"@type": "Organization", "name": "Mockco"},
            "jobLocation": {"@type": "Place", "address": location}, "identifier": str(job_id)}
    return f'<script type="application/ld+json">{json.dumps(data)}</script>'


def listing(page: int) -> str:
    items = "".join(
        f'<li class="job"><a href="/jobs/{jid}">{html.escape(title)}</a> '
        f'<span class="meta">{html.escape(loc)}</span>'
        + (f' · <span class="posted">{label}</span>' if label else "") + "</li>"
        for jid, title, loc, label, _, p in JOBS if p == page)
    nav = '<a href="/?page=2">Next page →</a>' if page == 1 else '<a href="/?page=1">← Previous page</a>'
    return PAGE.format(title=f"Mockco careers (page {page})", head="",
                       body=f"<h1>Open roles at Mockco</h1><p>Page {page} of 2</p><ul>{items}</ul><nav>{nav}</nav>")


def posting(job, today: date) -> str:
    jid, title, loc, _, age, _ = job
    body = (f"<h1>{html.escape(title)}</h1><p class='meta'>Mockco · {html.escape(loc)}</p>{DESCRIPTION}"
            f'<p><a href="/jobs/{jid}/apply">Apply for this job</a></p>')
    return PAGE.format(title=f"{title} at Mockco", head=jsonld(jid, title, loc, age, today), body=body)


def select(name: str, label: str, options: list[str], required: bool = True) -> str:
    opts = '<option value="">Select...</option>' + "".join(f"<option>{html.escape(o)}</option>" for o in options)
    req = " required" if required else ""
    return f'<label for="{name}">{label}{" *" if required else ""}</label><select id="{name}" name="{name}"{req}>{opts}</select>'


def text_input(name: str, label: str, required: bool = True, kind: str = "text") -> str:
    req = " required" if required else ""
    return f'<label for="{name}">{label}{" *" if required else ""}</label><input type="{kind}" id="{name}" name="{name}"{req}>'


def application(job) -> str:
    jid, title, *_ = job
    fields = "".join([
        text_input("first_name", "First name"), text_input("last_name", "Last name"),
        text_input("email", "Email", kind="email"), text_input("phone", "Phone", kind="tel"),
        text_input("location", "Location (city)"),
        text_input("linkedin", "LinkedIn profile", required=False), text_input("github", "GitHub", required=False),
        text_input("website", "Website / portfolio", required=False),
        '<label for="resume">Resume/CV *</label><input type="file" id="resume" name="resume" accept=".pdf,.docx" required>',
        '<label for="cover_letter">Cover letter</label><textarea id="cover_letter" name="cover_letter" rows="8"></textarea>',
        '<fieldset><legend>Are you legally authorized to work in the United States? *</legend>'
        '<label><input type="radio" name="work_auth" value="Yes" required> Yes</label>'
        '<label><input type="radio" name="work_auth" value="No"> No</label></fieldset>',
        select("sponsorship", "Will you now or in the future require visa sponsorship?", ["Yes", "No"]),
        select("hear_about", "How did you hear about this job?", ["Company careers page", "Job board", "Referral", "Other"]),
        text_input("start_date", "Earliest start date", required=False),
        text_input("salary", "Desired salary", required=False),
        '<label for="why_mockco">Why do you want to work at Mockco? (600 characters max) *</label>'
        '<textarea id="why_mockco" name="why_mockco" maxlength="600" rows="5" required></textarea>',
        '<label for="project">Tell us about a project you are proud of. (1000 characters max) *</label>'
        '<textarea id="project" name="project" maxlength="1000" rows="7" required></textarea>',
        select("drivers_license", "Do you have a valid driver's license?", ["Yes", "No"]),
        '<fieldset><legend>Voluntary self-identification</legend>',
        select("gender", "Gender", ["Female", "Male", "Non-binary", "Decline to self-identify"], required=False),
        select("race", "Race/ethnicity", ["American Indian or Alaska Native", "Asian", "Black or African American",
                                          "Hispanic or Latino", "Native Hawaiian or Other Pacific Islander", "White",
                                          "Two or more races", "Decline to self-identify"], required=False),
        select("veteran", "Veteran status", ["I am a protected veteran", "I am not a protected veteran",
                                             "I don't wish to answer"], required=False),
        select("disability", "Disability status", ["Yes, I have a disability", "No, I do not have a disability",
                                                   "I do not want to answer"], required=False),
        "</fieldset>",
        '<label><input type="checkbox" name="certify" value="yes" required> I certify that the information '
        'in this application is true and complete. *</label>',
    ])
    form = (f'<form method="post" action="/jobs/{jid}/apply" enctype="multipart/form-data">{fields}'
            '<p><button type="submit" id="submit">Submit application</button></p></form>')
    return PAGE.format(title=f"Apply: {title} at Mockco", head="", body=f"<h1>Apply: {html.escape(title)}</h1>{form}")


def parse_multipart(content_type: str, body: bytes) -> tuple[dict, dict]:
    message = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
        f"Content-Type: {content_type}\r\n\r\n".encode() + body)
    fields, files = {}, {}
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if filename is not None:
            files[name] = {"filename": filename, "size": len(payload)}
        else:
            fields[name] = payload.decode("utf-8", errors="replace")
    return fields, files


def make_server(port: int, record: Path, today: date | None = None) -> ThreadingHTTPServer:
    lock = threading.Lock()
    jobs = {job[0]: job for job in JOBS}
    not_found = PAGE.format(title="Not found", head="", body="<h1>Not found</h1>")

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, page: str) -> None:
            data = page.encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _job(self, parts):
            try:
                return jobs[int(parts[1])]
            except (IndexError, ValueError, KeyError):
                return None

        def do_GET(self):
            url = urlsplit(self.path)
            parts = [p for p in url.path.split("/") if p]
            if not parts:
                page = parse_qs(url.query).get("page", ["1"])[0]
                return self._send(200, listing(2 if page == "2" else 1))
            job = self._job(parts) if parts[0] == "jobs" else None
            if job and len(parts) == 2:
                return self._send(200, posting(job, today or date.today()))
            if job and parts[2:] == ["apply"]:
                return self._send(200, application(job))
            self._send(404, not_found)

        def do_POST(self):
            parts = [p for p in urlsplit(self.path).path.split("/") if p]
            job = self._job(parts) if parts[:1] == ["jobs"] and parts[2:] == ["apply"] else None
            if not job:
                return self._send(404, not_found)
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            fields, files = parse_multipart(self.headers.get("Content-Type", ""), body)
            entry = {"job_id": job[0], "title": job[1], "received_at": datetime.now(timezone.utc).isoformat(),
                     "fields": fields, "files": files}
            with lock, record.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry) + "\n")
            self._send(200, PAGE.format(title="Application received", head="",
                                        body=f"<h1>Application received</h1><p>Thanks, we received your application "
                                             f"for {html.escape(job[1])} (reference MOCK-{job[0]}).</p>"))

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--record", default="mock-submissions.jsonl")
    parser.add_argument("--today", help="YYYY-MM-DD; default is the real date")
    args = parser.parse_args()
    server = make_server(args.port, Path(args.record), date.fromisoformat(args.today) if args.today else None)
    print(f"Mockco mock careers site on http://127.0.0.1:{server.server_address[1]}/ (submissions -> {args.record})")
    server.serve_forever()


if __name__ == "__main__":
    main()
