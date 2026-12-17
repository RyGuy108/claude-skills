"""The applications log: one CSV row per posting the owner has acted on.

It exists so the skill never applies to the same job twice, and it is the
source for the owner's application tracker (see tracker.py). Two rows are the
same job, already handled, when their URLs reduce to the same job key (ATS
job ids are recognised, tracking parameters ignored) or when they share a
company and a job ID (from the job_id column or the site's ID in the URL),
whatever the titles say. Companies often repost a role for other locations
under new job IDs, so the same company with the same or a similar title under
another ID is only reported for the owner's information.
"""
from __future__ import annotations

import csv
import os
import re
import tempfile
from datetime import date
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

FIELDS = ["company", "role", "job_id", "location", "url", "posted_date", "date_applied", "status",
          "last_update", "notes"]
# Before the owner applies: found, skipped, drafted, declined. From submission on: submitted, then
# interview, offer or rejected. A row never goes back from the second group to the first.
PRE_STATUSES = ("found", "skipped", "drafted", "declined")
APPLIED_STATUSES = ("submitted", "interview", "offer", "rejected")
STATUSES = PRE_STATUSES[:3] + ("submitted", "declined") + APPLIED_STATUSES[1:]
TRACKING_PARAMS = re.compile(
    r"^(utm_.*|gh_src|source|src|ref|referrer|refid|trk|trackingid|lever-source.*|lever-origin|ashby_.*|"
    r"fbclid|gclid|ccuid|iis|iisn)$", re.I)
UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
APPLY_SUFFIX = re.compile(r"(/(apply|application|applymanually|apply-now|autofillwithresume|usemylastapplication))+$")
COMPANY_SUFFIX = re.compile(r"\b(inc|llc|ltd|limited|corp|corporation|co|company|gmbh|plc|pbc)\b\.?", re.I)
# Sites whose job key ends in the site's own job ID.
ID_SITES = ("greenhouse", "lever", "ashby", "workday", "handshake")
# What each kind of match from AppLog.matches means, for the owner. Only BLOCKING kinds mean the job
# was already handled; the others are notes.
MATCH_KINDS = {
    "same-job": "same job ID: already handled",
    "same-role": "same company and role, different posting: note only",
    "similar-role": "same company, similar role title, different posting: note only",
}
BLOCKING = ("same-job",)
# Title words rewritten before comparing titles, so wording differences between sites don't hide a match.
TITLE_WORDS = {
    "swe": "software engineer", "sde": "software engineer", "eng": "engineer", "engineering": "engineer",
    "engineers": "engineer", "internship": "intern", "interns": "intern", "ml": "machine learning",
    "ai": "artificial intelligence", "sr": "senior", "jr": "junior", "dev": "developer",
}
# Title words that never tell two roles apart: seasons, years and filler.
TITLE_NOISE = re.compile(r"^(summer|fall|autumn|winter|spring|20\d\d|and|of|the|for|a|an|in|at|to|with|"
                         r"position|role|opening|opportunity|program|job)$")
# Share of title words two titles must have in common (Jaccard) to be noted as similar. Titles of four
# words or fewer must therefore match word for word after normalizing, so one extra word such as
# "Quality" in "Software Quality Engineering Intern" keeps a different role apart.
SIMILAR_TITLE = 0.8


def job_key(url: str) -> str:
    """Reduce a posting or application URL to a stable job identity."""
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower().removeprefix("www.")
    path = APPLY_SUFFIX.sub("", parts.path.rstrip("/").lower()).rstrip("/")
    query = dict(parse_qsl(parts.query))

    if "gh_jid" in query:
        return f"greenhouse:{query['gh_jid']}"
    if "ashby_jid" in query:
        return f"ashby:{query['ashby_jid'].lower()}"
    if host.endswith("greenhouse.io"):
        m = re.search(r"/jobs/(\d+)", path)
        if m:
            return f"greenhouse:{m[1]}"
    if host.endswith("lever.co") or host.endswith("ashbyhq.com"):
        m = re.search(UUID, path)
        if m:
            return f"{'lever' if host.endswith('lever.co') else 'ashby'}:{m[0]}"
    if "myworkdayjobs.com" in host or "myworkdaysite.com" in host:
        segments = [s for s in path.split("/") if s]
        if "job" in segments:
            slug = segments[-1]
            requisition = slug.rsplit("_", 1)[-1] if "_" in slug else slug
            return f"workday:{host.split('.')[0]}:{requisition}"
    if host.endswith("joinhandshake.com"):
        m = re.search(r"/(?:jobs|job-search)/(\d+)", path)
        if m:
            return f"handshake:{m[1]}"

    kept = sorted((k.lower(), v) for k, v in query.items() if not TRACKING_PARAMS.match(k))
    return f"{host}{path}" + (f"?{urlencode(kept)}" if kept else "")


def norm_company(name: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", COMPANY_SUFFIX.sub(" ", name.lower())).split())


def norm_role(role: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9+# ]", " ", role.lower()).split())


def title_words(role: str) -> frozenset[str]:
    """The words of a role title that tell roles apart: abbreviations expanded, parenthetical notes
    (usually a location), seasons, years, punctuation and filler dropped."""
    text = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", role.lower())
    words = " ".join(TITLE_WORDS.get(w, w) for w in re.sub(r"[^a-z0-9+# ]", " ", text).split())
    return frozenset(w for w in words.split() if not TITLE_NOISE.match(w))


def same_title(a: str, b: str) -> bool:
    """Titles equal once normalized (see title_words)."""
    x, y = title_words(a), title_words(b)
    return x == y if x and y else norm_role(a) == norm_role(b)


def similar_titles(a: str, b: str) -> bool:
    x, y = title_words(a), title_words(b)
    return bool(x and y) and len(x & y) / len(x | y) >= SIMILAR_TITLE


def url_job_id(url: str) -> str:
    """The site's own job ID in a posting URL, when its job key carries one."""
    site, _, rest = job_key(url).partition(":") if url else ("", "", "")
    return rest.rsplit(":", 1)[-1] if site in ID_SITES else ""


def norm_job_id(job_id: str) -> str:
    return re.sub(r"[^a-z0-9]", "", job_id.lower())


class AppLog:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.rows: list[dict] = []
        if self.path.is_file():
            # Logs written before the tracker columns existed load with those columns blank.
            with self.path.open(newline="", encoding="utf-8") as handle:
                self.rows = [{k: (row.get(k) or "") for k in FIELDS} for row in csv.DictReader(handle)]

    def matches(self, url: str = "", company: str = "", role: str = "", job_id: str = "") -> list[tuple[str, dict]]:
        """Logged rows related to this job, with their kind (see MATCH_KINDS).

        'same-job' (blocking), whatever the titles: the URLs reduce to one job
        key, or the job IDs (given, or taken from an ATS URL) are equal within
        one company (or the given ID, when no company is). Not blocking: the
        same company with the same ('same-role') or a similar ('similar-role')
        title under another or no job ID."""
        key = job_key(url) if url else None
        jid = norm_job_id(job_id)
        jids = {i for i in (jid, norm_job_id(url_job_id(url))) if i}
        found = []
        for row in self.rows:
            same_company = bool(company) and norm_company(row["company"]) == norm_company(company)
            row_jids = {i for i in (norm_job_id(row["job_id"]), norm_job_id(url_job_id(row["url"]))) if i}
            # A bare ID is only unique within one company; with no company given, only an ID the
            # owner gave counts, as a URL's own ID is already part of its job key.
            same_id = (bool(key and row["url"] and job_key(row["url"]) == key)
                       or bool(jids & row_jids) and same_company or bool(not company and jid in row_jids))
            if same_id:
                found.append(("same-job", row))
            elif same_company and role and same_title(row["role"], role):
                found.append(("same-role", row))
            elif same_company and role and similar_titles(row["role"], role):
                found.append(("similar-role", row))
        return found

    def find(self, url: str = "", company: str = "", role: str = "", job_id: str = "") -> dict | None:
        """The row for this job, for updating it. A URL or a job ID decides when
        given; company and role alone decide only when neither is."""
        if url:
            key = job_key(url)
            row = next((r for r in self.rows if r["url"] and job_key(r["url"]) == key), None)
            if row is not None or not job_id:
                return row
        if job_id:
            jid = norm_job_id(job_id)
            return next((r for r in self.rows if r["job_id"] and norm_job_id(r["job_id"]) == jid
                         and (not company or norm_company(r["company"]) == norm_company(company))), None)
        if company and role:
            return next((r for r in self.rows if norm_company(r["company"]) == norm_company(company)
                         and norm_role(r["role"]) == norm_role(role)), None)
        return None

    def upsert(self, *, url: str = "", company: str = "", role: str = "", posted_date: str = "",
               status: str, date_applied: str = "", notes: str = "", job_id: str = "", location: str = "",
               today: date | None = None, save: bool = True) -> dict:
        if status not in STATUSES:
            raise ValueError(f"status must be one of {', '.join(STATUSES)}")
        if not (url or job_id or (company and role)):
            raise ValueError("say which job: --url, --job-id, or --company and --role")
        today_s = (today or date.today()).isoformat()
        row = self.find(url, company, role, job_id)
        if row is None:
            if not (company and role):
                raise ValueError("a new log row needs --company and --role")
            row = {k: "" for k in FIELDS}
            self.rows.append(row)
        elif row["status"] in APPLIED_STATUSES and status not in APPLIED_STATUSES:
            raise ValueError(f"{row['company']} | {row['role']} is already logged as {row['status']} "
                             f"(applied {row['date_applied'] or 'on an unknown date'}); not moving it back to {status}")
        if not (job_id or row["job_id"]):
            job_id = url_job_id(row["url"] or url)
        if status == "submitted" and not (date_applied or row["date_applied"]):
            date_applied = today_s
        if status != row["status"]:
            row["last_update"] = today_s
        updates = {"company": company, "role": role, "url": url if not row["url"] else "", "job_id": job_id,
                   "location": location,
                   "posted_date": posted_date, "status": status, "date_applied": date_applied, "notes": notes}
        row.update({k: v for k, v in updates.items() if v})
        if save:
            self.save()
        return row

    def save(self) -> None:
        """Write atomically so an interrupted run never truncates the log."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".applications-", suffix=".csv")
        try:
            with os.fdopen(fd, "w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerows(self.rows)
            os.replace(tmp, self.path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
