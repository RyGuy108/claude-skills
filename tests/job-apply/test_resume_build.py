"""Tailored resume: plans may select, reorder and reword, never add facts;
output is one page in a valid PDF and a valid DOCX."""
import copy
import json
import re
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from support import FIXTURE, jobkit
from doc_render import LayoutError, PageOverflow, layout, render_docx, render_pdf
from profile_store import Profile
from resume_build import PlanError, build_blocks

PROFILE = Profile.load(FIXTURE)
PLAN = {
    "target": "Lumen Health - Backend Engineer",
    "summary": {"text": "Software engineer who builds Python and PostgreSQL services.", "refs": ["experience:fernwood"]},
    "sections": [
        {"title": "Experience", "entries": [
            {"ref": "experience:fernwood", "stack": ["Python", "FastAPI", "PostgreSQL"], "bullets": [
                {"ref": "experience:fernwood/1"},
                {"ref": "experience:fernwood/3",
                 "text": "Cut the route dashboard's load time from 9 seconds to under 2 seconds with PostgreSQL indexes"}]},
            {"ref": "experience:psu-ta", "bullets": [{"ref": "experience:psu-ta/1"}]}]},
        {"title": "Projects", "entries": [
            {"ref": "projects:pantry-planner", "bullets": [{"ref": "projects:pantry-planner/2"}]}]},
        {"title": "Education", "entries": [{"ref": "education:psu"}]},
        {"title": "Skills", "lines": [{"label": "Languages", "items": ["Python", "Go", "SQL"]}]},
    ],
}
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
PPR_ORDER = ["pBdr", "tabs", "spacing", "ind", "jc"]


def problems(plan):
    return problems_for(plan, PROFILE)


def problems_for(plan, profile):
    try:
        build_blocks(plan, profile)
    except PlanError as exc:
        return exc.problems
    raise AssertionError("plan was accepted")


class PlanTests(unittest.TestCase):
    def test_valid_plan_resolves_in_order(self):
        blocks = build_blocks(PLAN, PROFILE)
        self.assertEqual(blocks[0], ("name", "Jordan Rivera"))
        self.assertIn("jordan.rivera@example.com", blocks[1][1])
        entry = next(b for b in blocks if b[0] == "entry")
        self.assertEqual(entry, ("entry", "Software Engineer Intern", ", Fernwood Logistics, Portland, OR",
                                 "Jun 2024 – Sep 2024"))
        bullets = [b[1] for b in blocks if b[0] == "bullet"]
        self.assertTrue(bullets[1].startswith("Cut the route dashboard's load time"))

    def test_rewording_cannot_add_tools_or_numbers(self):
        plan = copy.deepcopy(PLAN)
        plan["sections"][0]["entries"][0]["bullets"][0]["text"] = (
            "Built a Kafka service on Kubernetes that cut complaints by 30%")
        found = problems(plan)
        self.assertTrue(any("Kafka" in p and "Kubernetes" in p and "30" in p for p in found), found)

    def test_rewording_cannot_lead_with_a_new_tool(self):
        plan = copy.deepcopy(PLAN)
        for tool in ("Kubernetes", "Spring", "Sterling"):
            plan["sections"][0]["entries"][0]["bullets"][0]["text"] = f"{tool} migrations for the dispatch team"
            found = problems(plan)
            self.assertTrue(any(tool in p for p in found), found)

    def test_skills_stack_and_bullet_refs_must_exist(self):
        plan = copy.deepcopy(PLAN)
        plan["sections"][-1]["lines"][0]["items"].append("Rust")
        plan["sections"][0]["entries"][0]["stack"].append("Django")
        plan["sections"][0]["entries"][0]["bullets"].append({"ref": "projects:trailcast/1"})
        plan["sections"][1]["entries"].append({"ref": "projects:nope"})
        found = "\n".join(problems(plan))
        for expected in ("skill 'Rust' is not in the profile", "stack item 'Django' is not part of this entry",
                         "'projects:trailcast/1' is not one of this entry's bullets", "unknown entry 'projects:nope'"):
            self.assertIn(expected, found)

    def test_template_placeholders_never_reach_the_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("profile.toml", "answers.toml", "hooks.md"):
                text = Path(FIXTURE, name).read_text()
                Path(tmp, name).write_text(text.replace('location = "Portland, OR"', 'location = "<CITY, STATE>"', 1))
            found = problems_for(PLAN, Profile.load(Path(tmp)))
        self.assertTrue(any("<CITY, STATE>" in p for p in found), found)

    def test_summary_must_be_supported(self):
        plan = copy.deepcopy(PLAN)
        plan["summary"] = {"text": "Senior engineer with 8 years of Java.", "refs": ["experience:fernwood"]}
        self.assertTrue(any("summary" in p for p in problems(plan)))


class RenderTests(unittest.TestCase):
    def test_pdf_is_one_valid_page_with_real_text(self):
        lines, used = layout(build_blocks(PLAN, PROFILE))
        self.assertLess(used, 1.0)
        pdf = render_pdf(lines, "Jordan Rivera resume", "Jordan Rivera")
        self.assertTrue(pdf.startswith(b"%PDF-1.4"))
        self.assertIn(b"/Count 1", pdf)
        self.assertIn(b"(Built a FastAPI service that predicts delivery arrival times", pdf)
        xref = int(re.search(rb"startxref\n(\d+)", pdf)[1])
        offsets = re.findall(rb"(\d{10}) 00000 n", pdf[xref:])
        for number, offset in enumerate(offsets, start=1):
            self.assertTrue(pdf[int(offset):].startswith(f"{number} 0 obj".encode()), number)

    def test_docx_is_well_formed_with_schema_ordered_paragraph_properties(self):
        docx = render_docx(build_blocks(PLAN, PROFILE), "Jordan Rivera resume", "Jordan Rivera")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "r.docx")
            path.write_bytes(docx)
            with zipfile.ZipFile(path) as archive:
                self.assertEqual(set(archive.namelist()),
                                 {"[Content_Types].xml", "_rels/.rels", "word/document.xml", "docProps/core.xml"})
                root = ElementTree.fromstring(archive.read("word/document.xml"))
        text = "".join(t.text or "" for t in root.iter(f"{W}t"))
        self.assertIn("Cut the coordinator's weekly scheduling work", text)
        for ppr in root.iter(f"{W}pPr"):
            tags = [child.tag.removeprefix(W) for child in ppr]
            self.assertEqual(tags, sorted(tags, key=PPR_ORDER.index))

    def test_long_contact_line_wraps_inside_the_margins(self):
        from doc_render import MARGIN_X, PAGE_W, width
        blocks = build_blocks(PLAN, PROFILE)
        blocks[1] = ("contact", " · ".join([blocks[1][1]] + ["https://www.linkedin.com/in/someone-with-a-long-handle"] * 3))
        lines, _ = layout(blocks)
        first_rule = next(i for i, line in enumerate(lines) if line.rule)
        contact = lines[1:first_rule]  # rows between the name and the first section heading
        self.assertGreaterEqual(len(contact), 2)
        for line in contact:
            run = line.runs[0]
            self.assertGreaterEqual(run.x, MARGIN_X)
            self.assertLessEqual(run.x + width(run.text, run.font, run.size), PAGE_W - MARGIN_X + 0.01)

    def test_entry_details_print_profile_values_only(self):
        plan = copy.deepcopy(PLAN)
        plan["sections"][2]["entries"][0]["details"] = ["gpa"]
        self.assertIn(("sub", "GPA: 3.7"), build_blocks(plan, PROFILE))
        plan["sections"][2]["entries"][0]["details"] = ["honors"]
        self.assertTrue(any("detail 'honors'" in p for p in problems(plan)))

    def test_section_titles_and_line_labels_cannot_add_claims(self):
        plan = copy.deepcopy(PLAN)
        plan["sections"][-1]["lines"][0]["label"] = "AWS Certified"
        plan["sections"][0]["title"] = "Kubernetes Experience"
        found = problems(plan)
        self.assertTrue(any("line label 'AWS Certified'" in p and "Certified" in p for p in found), found)
        self.assertTrue(any("section title 'Kubernetes Experience'" in p and "Kubernetes" in p for p in found), found)

    def test_characters_the_pdf_cannot_print_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(FIXTURE, tmp, dirs_exist_ok=True)
            path = Path(tmp, "profile.toml")
            path.write_text(path.read_text().replace('name = "Jordan Rivera"', 'name = "Łukasz Wójcik"'))
            found = problems_for(PLAN, Profile.load(Path(tmp)))
        self.assertTrue(any("cannot print Ł" in p for p in found), found)
        self.assertFalse(any("ó" in p.split("print", 1)[1] for p in found if "cannot print" in p), found)

    def test_entry_heading_that_would_overprint_its_dates_is_rejected(self):
        blocks = build_blocks(PLAN, PROFILE)
        i = next(i for i, b in enumerate(blocks) if b[0] == "entry")
        blocks[i] = ("entry", "Senior Software Engineer, Platform Infrastructure",
                     ", Fernwood Logistics International, Portland, OR", "Jun 2025 – Present")
        with self.assertRaises(LayoutError):
            layout(blocks)

    def test_too_much_content_is_rejected_not_shrunk(self):
        plan = copy.deepcopy(PLAN)
        entry = plan["sections"][0]["entries"][0]
        entry["bullets"] = entry["bullets"] * 30
        with self.assertRaises(PageOverflow):
            layout(build_blocks(plan, PROFILE))

    def test_cli_writes_both_files_or_explains_why_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan_path = Path(tmp, "plan.json")
            plan_path.write_text(json.dumps(PLAN))
            ok = jobkit("resume", "build", str(plan_path), "--out-dir", tmp)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertTrue(Path(tmp, "resume.pdf").stat().st_size > 1000)
            self.assertTrue(Path(tmp, "resume.docx").stat().st_size > 1000)
            bad = copy.deepcopy(PLAN)
            bad["sections"][-1]["lines"][0]["items"] = ["COBOL"]
            plan_path.write_text(json.dumps(bad))
            rejected = jobkit("resume", "build", str(plan_path), "--out-dir", str(Path(tmp, "bad")))
            self.assertEqual(rejected.returncode, 1)
            self.assertIn("skill 'COBOL' is not in the profile", rejected.stdout)
            self.assertFalse(Path(tmp, "bad").exists())


if __name__ == "__main__":
    unittest.main()
