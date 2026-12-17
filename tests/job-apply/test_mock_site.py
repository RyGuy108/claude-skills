"""The local mock careers site, and the listing-page walk the skill performs
on it: collect postings across pages, prefer JSON-LD dates, classify."""
import importlib.util
import json
import re
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import uuid
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path

from support import REPO
from posting_dates import classify, parse_posted

spec = importlib.util.spec_from_file_location("mock_serve", REPO / "tests" / "job-apply" / "mock-site" / "serve.py")
serve = importlib.util.module_from_spec(spec)
spec.loader.exec_module(serve)

TODAY = date(2026, 12, 7)


class FormFields(HTMLParser):
    """Named form controls with their attributes, and each select's options."""

    def __init__(self):
        super().__init__()
        self.fields, self.options, self._select, self._option = {}, {}, None, False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("input", "textarea", "select") and "name" in attrs:
            self.fields.setdefault(attrs["name"], {"tag": tag, **attrs})
        if tag == "select":
            self._select = attrs.get("name")
            self.options[self._select] = []
        self._option = tag == "option" and self._select is not None

    def handle_endtag(self, tag):
        if tag == "select":
            self._select = None
        if tag == "option":
            self._option = False

    def handle_data(self, data):
        if self._option:
            self.options[self._select].append(data)


class MockSiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.record = Path(cls.tmp.name) / "submissions.jsonl"
        cls.server = serve.make_server(0, cls.record, TODAY)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=10) as response:
            return response.read().decode()

    def walk_listing(self):
        """What the skill does: follow pagination, read labels, open postings for JSON-LD."""
        candidates, path = [], "/"
        while path:
            page = self.get(path)
            for jid, title, label in re.findall(
                    r'<a href="/jobs/(\d+)">([^<]+)</a>.*?(?:<span class="posted">([^<]+)</span>)?</li>', page):
                posting = self.get(f"/jobs/{jid}")
                found = re.search(r'"datePosted": "([^"]+)"', posting)
                candidates.append({"id": int(jid), "title": title,
                                   "posted": found[1] if found else (label or None),
                                   "date_source": "json-ld" if found else "listing text"})
            nxt = re.search(r'<a href="(/\?page=\d+)">Next page', page)
            path = nxt[1] if nxt else None
        return candidates

    def test_listing_walk_classifies_every_posting(self):
        candidates = self.walk_listing()
        self.assertEqual(len(candidates), 7)
        got = {c["id"]: classify(parse_posted(c["posted"], TODAY))[0] for c in candidates}
        self.assertEqual(got, {101: "recent", 102: "recent", 103: "stale", 104: "unverified",
                               105: "stale", 106: "recent", 107: "stale"})

    def test_listing_label_alone_would_be_ambiguous(self):
        # Job 105 shows "1 week ago"; only its posting page proves it is 8 days old.
        self.assertIn("Posted 1 week ago", self.get("/"))
        self.assertEqual(classify(parse_posted("Posted 1 week ago", TODAY))[0], "unverified")
        self.assertIn(f'"datePosted": "{(TODAY - timedelta(days=8)).isoformat()}"', self.get("/jobs/105"))

    def test_application_form_has_limits_and_required_fields(self):
        form = FormFields()
        form.feed(self.get("/jobs/101/apply"))
        self.assertEqual(form.fields["why_mockco"]["tag"], "textarea")
        self.assertEqual(form.fields["why_mockco"]["maxlength"], "600")
        self.assertEqual((form.fields["resume"]["tag"], form.fields["resume"]["type"]), ("input", "file"))
        self.assertIn("required", form.fields["resume"])
        self.assertIn("required", form.fields["drivers_license"])
        self.assertIn("Decline to self-identify", form.options["gender"])
        self.assertNotIn("required", form.fields["gender"])

    def test_nothing_is_recorded_until_the_form_is_posted(self):
        self.get("/jobs/101/apply")
        self.assertFalse(self.record.exists())
        boundary = uuid.uuid4().hex
        parts = [("first_name", "Jordan"), ("why_mockco", "Because of the food banks.")]
        body = b"".join(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                        for k, v in parts)
        body += (f'--{boundary}\r\nContent-Disposition: form-data; name="resume"; filename="resume.pdf"\r\n'
                 f"Content-Type: application/pdf\r\n\r\n").encode() + b"%PDF-1.4 test\r\n" + f"--{boundary}--\r\n".encode()
        request = urllib.request.Request(self.base + "/jobs/101/apply", data=body, method="POST",
                                         headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        with urllib.request.urlopen(request, timeout=10) as response:
            self.assertIn("Application received", response.read().decode())
        entry = json.loads(self.record.read_text().splitlines()[-1])
        self.assertEqual(entry["job_id"], 101)
        self.assertEqual(entry["fields"]["first_name"], "Jordan")
        self.assertEqual(entry["files"]["resume"], {"filename": "resume.pdf", "size": 13})

    def test_unknown_pages_are_404(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.get("/jobs/999")
        caught.exception.close()
        self.assertEqual(caught.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
