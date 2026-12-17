"""Pull the useful parts out of a job post: title, level, skills, must-haves, responsibilities.

Plain heuristics, no model calls, so the same post always gives the same answer.
The skill reads the result and explains it; it is a starting point, not a verdict.
"""
from __future__ import annotations

import re

# Canonical skill -> patterns (matched case-insensitively on word boundaries).
SKILLS: dict[str, dict[str, list[str]]] = {
    "languages": {
        "python": [r"python"], "java": [r"java(?!script)"], "c++": [r"c\+\+", r"cpp"],
        "c": [r"(?<![\w+#])c(?![\w+#])(?=\s*(?:,|/|and|or|\)|$))"], "c#": [r"c#"],
        "go": [r"golang", r"\bgo\b(?=\s*(?:,|/|and|or|\)|$))"], "rust": [r"rust"],
        "typescript": [r"typescript", r"\bts\b"], "javascript": [r"javascript", r"\bjs\b"],
        "kotlin": [r"kotlin"], "swift": [r"swift"], "scala": [r"scala"], "ruby": [r"ruby"],
        "sql": [r"sql"], "r": [r"\br\b(?=\s*(?:,|/|and|or|\)))"], "ocaml": [r"ocaml"],
        "verilog": [r"verilog", r"systemverilog"], "cuda": [r"cuda"], "bash": [r"bash", r"shell scripting"],
    },
    "frameworks": {
        "react": [r"react(?!ive)"], "next.js": [r"next\.?js"], "node.js": [r"node\.?js", r"\bnode\b"],
        "django": [r"django"], "flask": [r"flask"], "fastapi": [r"fastapi"], "spring": [r"spring"],
        "rails": [r"rails"], "vue": [r"vue"], "svelte": [r"svelte"], "graphql": [r"graphql"],
    },
    "infrastructure": {
        "aws": [r"aws", r"amazon web services"], "gcp": [r"gcp", r"google cloud"], "azure": [r"azure"],
        "docker": [r"docker", r"containers?"], "kubernetes": [r"kubernetes", r"k8s"],
        "terraform": [r"terraform"], "linux": [r"linux"], "ci/cd": [r"ci/cd", r"continuous integration"],
        "distributed systems": [r"distributed systems?"], "microservices": [r"microservices?"],
    },
    "data": {
        "postgres": [r"postgres(?:ql)?"], "mysql": [r"mysql"], "redis": [r"redis"], "kafka": [r"kafka"],
        "spark": [r"spark"], "airflow": [r"airflow"], "snowflake": [r"snowflake"], "dbt": [r"dbt"],
        "mongodb": [r"mongo(?:db)?"], "elasticsearch": [r"elasticsearch", r"opensearch"],
    },
    "ml": {
        "pytorch": [r"pytorch", r"torch"], "tensorflow": [r"tensorflow"], "jax": [r"jax"],
        "llms": [r"llms?", r"large language models?"], "machine learning": [r"machine learning", r"\bml\b"],
        "deep learning": [r"deep learning"], "nlp": [r"nlp", r"natural language"],
        "computer vision": [r"computer vision"], "rag": [r"\brag\b", r"retrieval[- ]augmented"],
        "evals": [r"evals?\b", r"evaluations?"], "reinforcement learning": [r"reinforcement learning", r"\brl\b"],
    },
    "domains": {
        "trading": [r"trading", r"market making"], "statistics": [r"statistics", r"statistical"],
        "probability": [r"probability"], "security": [r"security"], "compilers": [r"compilers?"],
        "embedded": [r"embedded", r"firmware"], "browser extensions": [r"browser extensions?", r"chrome extensions?"],
        "developer tools": [r"developer tools", r"devtools"], "databases": [r"database internals", r"storage engines?"],
    },
}

SENIORITY = [
    ("intern", [r"\bintern(ship)?s?\b", r"co-?op"]),
    ("new grad", [r"new grad(uate)?", r"recent graduates?", r"university grad", r"entry[- ]level"]),
    ("junior", [r"junior", r"\bjr\.?\b"]),
    ("senior", [r"senior", r"\bsr\.?\b"]),
    ("staff+", [r"\bstaff\b", r"principal"]),
    ("founding", [r"founding (?:engineer|member|team)"]),
]

HEADINGS = {
    "must": [r"requirements?", r"qualifications?", r"must[- ]haves?", r"what you(?:'ll)? need",
             r"what we(?:'re)? looking for", r"you have", r"about you", r"minimum qualifications?"],
    "nice": [r"nice[- ]to[- ]haves?", r"preferred", r"bonus", r"pluses?", r"good to have", r"extra credit"],
    "duties": [r"responsibilities", r"what you(?:'ll)? do", r"the role", r"day[- ]to[- ]day", r"you will",
               r"what you'll work on", r"in this role"],
    "other": [r"benefits", r"perks", r"about us", r"about the company", r"compensation", r"equal opportunity",
              r"who we are", r"our stack", r"tech stack"],
}

BULLET = re.compile(r"^\s*(?:[-*•●▪]|\d+[.)])\s+")


def _rx(p: str) -> re.Pattern:
    if p.startswith(r"\b") or p.startswith("(?"):
        return re.compile(p, re.I)
    return re.compile(rf"(?<![\w]){p}(?![\w])", re.I)


_SKILL_RX = {group: {name: [_rx(p) for p in pats] for name, pats in items.items()}
             for group, items in SKILLS.items()}


def _heading_kind(line: str) -> str | None:
    s = line.strip().strip("#*:_ ").strip()
    if not s or len(s) > 60 or BULLET.match(line):
        return None
    for kind, pats in HEADINGS.items():
        for p in pats:
            if re.fullmatch(rf"(?:{p})\b.*", s, re.I) and len(s.split()) <= 7:
                return kind
    return None


def find_skills(text: str) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for group, items in _SKILL_RX.items():
        hits = [name for name, rxs in items.items() if any(r.search(text) for r in rxs)]
        if hits:
            found[group] = sorted(hits)
    return found


def flat(skills: dict[str, list[str]]) -> set[str]:
    return {s for v in skills.values() for s in v}


def normalize_skill(s: str) -> str:
    s = s.strip().lower()
    for items in SKILLS.values():
        for name, pats in items.items():
            if s == name or any(re.fullmatch(p.replace(r"\b", ""), s, re.I) for p in pats if "(?" not in p):
                return name
    return s


def parse(text: str, user_skills: list[str] | None = None) -> dict:
    lines = [ln.rstrip() for ln in text.splitlines()]
    nonblank = [ln.strip() for ln in lines if ln.strip()]
    title = nonblank[0].strip("#* ") if nonblank else ""

    sections: dict[str, list[str]] = {"must": [], "nice": [], "duties": [], "other": [], "intro": []}
    current = "intro"
    had_bullets = False
    for ln in lines:
        kind = _heading_kind(ln)
        if kind:
            current, had_bullets = kind, False
            continue
        if not ln.strip():
            continue
        is_bullet = bool(BULLET.match(ln))
        if current in ("must", "nice", "duties") and had_bullets and not is_bullet:
            # A plain line after a bulleted list usually starts another part of the post.
            current = "other"
        had_bullets = had_bullets or is_bullet
        sections[current].append(BULLET.sub("", ln).strip())

    lower = text.lower()
    seniority = [name for name, pats in SENIORITY if any(re.search(p, lower) for p in pats)]
    years = sorted({int(m) for m in re.findall(r"(\d{1,2})\+?\s*(?:years|yrs)", lower)})
    remote = None
    if re.search(r"\bremote\b", lower):
        remote = "hybrid" if re.search(r"\bhybrid\b", lower) else "remote"
    elif re.search(r"\bhybrid\b", lower):
        remote = "hybrid"
    elif re.search(r"\bon[- ]?site\b|in[- ]office|in person", lower):
        remote = "onsite"

    all_skills = find_skills(text)
    must_skills = flat(find_skills("\n".join(sections["must"])))
    nice_skills = flat(find_skills("\n".join(sections["nice"])))
    result = {
        "title": title,
        "seniority": seniority,
        "years_asked": years,
        "work_mode": remote,
        "skills": all_skills,
        "must_have_skills": sorted(must_skills),
        "nice_to_have_skills": sorted(nice_skills - must_skills),
        "must_have": sections["must"][:25],
        "nice_to_have": sections["nice"][:25],
        "responsibilities": sections["duties"][:25],
    }
    if user_skills is not None:
        mine = {normalize_skill(s) for s in user_skills if s.strip()}
        wanted = must_skills or flat(all_skills)
        result["match"] = {
            "have": sorted(wanted & mine),
            "missing": sorted(wanted - mine),
            "extra_from_post": sorted((flat(all_skills) - wanted) & mine),
        }
        notes = []
        if years and min(years) >= 3 and not any(s in seniority for s in ("intern", "new grad")):
            notes.append(f"asks for {min(years)}+ years of experience")
        if result["match"]["missing"] and len(result["match"]["missing"]) > len(result["match"]["have"]):
            notes.append("more must-have skills missing than matched")
        result["fit_notes"] = notes
    return result
