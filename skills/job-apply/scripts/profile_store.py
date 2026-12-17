"""Find, load and index the owner's private profile.

The profile is a directory (git-ignored) holding:
  profile.toml   facts: contact, links, work authorization, education,
                 experience, projects, skills, awards, preferences
  answers.toml   reusable answers to common application questions + EEO
  hooks.md       the owner's own guidance on hooks, themes and tone
  resumes/       master resume and CV files

Every piece of the profile can be cited by an id, which is what the trace
check and the resume builder use to tie generated text back to its source:
  section            a whole top-level table or list    (contact, skills)
  section.key        one field of a table               (answers.salary_expectation)
  section:id         one entry of a list                (experience:acme)
  section:id/N       bullet N (1-based) of that entry   (experience:acme/2)
  hooks              the hooks.md file
"""
from __future__ import annotations

import os
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = SKILL_DIR / "assets" / "profile-template"
PROFILE_FILES = ("profile.toml", "answers.toml")
PLACEHOLDER = re.compile(r"<[A-Z][A-Z0-9 _/'.,:-]*>")
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*$")
SKIP_KEYS = {"id", "draft"}
SKILL_LIST_KEYS = {"stack", "skills", "tools"}


class ProfileError(Exception):
    pass


REPO_PROFILE = SKILL_DIR.parent.parent / "profile"
HOME_PROFILE = Path.home() / ".job-apply" / "profile"


def default_profile_dir() -> Path:
    """Where `profile init` writes: $JOB_APPLY_PROFILE, else <repo>/profile in a
    git checkout, else ~/.job-apply/profile. A plugin install lives in a cache
    that is replaced on every update, so the profile must not go there."""
    env = os.environ.get("JOB_APPLY_PROFILE")
    if env:
        return Path(env).expanduser()
    if (SKILL_DIR.parent.parent / ".git").exists():
        return REPO_PROFILE
    return HOME_PROFILE


def find_profile_dir(explicit: str | None = None) -> Path:
    """Resolve the profile: --profile, $JOB_APPLY_PROFILE, a profile bundled
    inside the skill (web uploads), <repo>/profile next to the skill, then
    ~/.job-apply/profile (plugin installs)."""
    if explicit:
        return Path(explicit).expanduser()
    env = os.environ.get("JOB_APPLY_PROFILE")
    if env:
        return Path(env).expanduser()
    for candidate in (SKILL_DIR / "profile", REPO_PROFILE, HOME_PROFILE):
        if (candidate / "profile.toml").is_file():
            return candidate
    raise ProfileError(
        "No profile found. Run `jobkit.py profile init` to create one from the "
        "template, or pass --profile DIR / set JOB_APPLY_PROFILE."
    )


@dataclass
class Source:
    id: str
    text: str
    draft: bool = False


def _flatten(value) -> list[str]:
    if isinstance(value, bool):
        return []
    if isinstance(value, (str, int, float)):
        return [str(value)]
    if isinstance(value, dict):
        return [s for k, v in value.items() if k not in SKIP_KEYS for s in _flatten(v)]
    if isinstance(value, list):
        return [s for v in value for s in _flatten(v)]
    return [str(value)]


def _text(value) -> str:
    return "\n".join(_flatten(value))


def _is_entry_list(value) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(v, dict) for v in value)


@dataclass
class Profile:
    root: Path
    data: dict
    hooks: str = ""
    sources: dict[str, Source] = field(default_factory=dict)

    @classmethod
    def load(cls, root: Path) -> "Profile":
        root = Path(root)
        if not (root / "profile.toml").is_file():
            raise ProfileError(f"{root}/profile.toml not found")
        data: dict = {}
        for name in PROFILE_FILES:
            path = root / name
            if not path.is_file():
                continue
            try:
                parsed = tomllib.loads(path.read_text(encoding="utf-8"))
            except tomllib.TOMLDecodeError as exc:
                raise ProfileError(f"{path}: {exc}") from exc
            clash = set(parsed) & set(data)
            if clash:
                raise ProfileError(f"{path}: sections already defined in another file: {sorted(clash)}")
            data.update(parsed)
        hooks_path = root / "hooks.md"
        hooks = hooks_path.read_text(encoding="utf-8") if hooks_path.is_file() else ""
        profile = cls(root=root, data=data, hooks=hooks)
        profile.sources = profile._index()
        return profile

    def _index(self) -> dict[str, Source]:
        sources: dict[str, Source] = {}
        for section, value in self.data.items():
            if isinstance(value, dict):
                draft = bool(value.get("draft"))
                sources[section] = Source(section, _text(value), draft)
                for key, item in value.items():
                    if key not in SKIP_KEYS:
                        sources[f"{section}.{key}"] = Source(f"{section}.{key}", _text(item), draft)
            elif _is_entry_list(value):
                sources[section] = Source(section, _text(value))
                for entry in value:
                    entry_id = entry.get("id")
                    if not entry_id:
                        continue
                    draft = bool(entry.get("draft"))
                    base = f"{section}:{entry_id}"
                    sources[base] = Source(base, _text(entry), draft)
                    header = _text({k: v for k, v in entry.items() if k != "bullets"})
                    for n, bullet in enumerate(entry.get("bullets", []), start=1):
                        sources[f"{base}/{n}"] = Source(f"{base}/{n}", f"{bullet}\n{header}", draft)
            else:
                sources[section] = Source(section, _text(value))
        if self.hooks.strip():
            sources["hooks"] = Source("hooks", self.hooks)
        return sources

    def entry(self, ref: str) -> dict | None:
        """Return the list entry named by 'section:id'."""
        section, _, entry_id = ref.partition(":")
        value = self.data.get(section)
        if not _is_entry_list(value):
            return None
        return next((item for item in value if item.get("id") == entry_id), None)

    def owner_name_parts(self) -> list[str]:
        name = str(self.data.get("contact", {}).get("name", ""))
        return [part for part in name.split() if not PLACEHOLDER.search(part)]

    def skill_vocabulary(self) -> set[str]:
        """Every skill or tool the profile names: the [skills] lists plus any
        entry's stack/skills/tools list, lowercased."""
        vocab: set[str] = set()
        for value in (self.data.get("skills") or {}).values():
            if isinstance(value, list):
                vocab.update(str(v).strip().lower() for v in value)
        for value in self.data.values():
            if _is_entry_list(value):
                for entry in value:
                    for key in SKILL_LIST_KEYS & entry.keys():
                        if isinstance(entry[key], list):
                            vocab.update(str(v).strip().lower() for v in entry[key])
        return {v for v in vocab if v}

    def check(self) -> tuple[list[str], list[str], list[str]]:
        """Return (errors, warnings, notes) about the profile's completeness."""
        errors: list[str] = []
        warnings: list[str] = []
        notes: list[str] = []
        contact = self.data.get("contact", {})
        for key in ("name", "email", "phone", "location"):
            if not str(contact.get(key, "")).strip():
                errors.append(f"contact.{key} is empty")
        if not self.data.get("experience") and not self.data.get("projects"):
            errors.append("profile has no [[experience]] or [[projects]] entries")
        for section, value in self.data.items():
            if _is_entry_list(value):
                seen: set[str] = set()
                for n, entry in enumerate(value, start=1):
                    entry_id = entry.get("id")
                    if not entry_id:
                        errors.append(f"[[{section}]] entry {n} has no id")
                    elif not ID_PATTERN.match(str(entry_id)):
                        errors.append(f"{section}:{entry_id} id must be lowercase letters, digits and hyphens")
                    elif entry_id in seen:
                        errors.append(f"{section}:{entry_id} id is used twice")
                    else:
                        seen.add(entry_id)
                    if entry.get("draft"):
                        warnings.append(f"{section}:{entry_id} is marked draft = true (not yet confirmed by the owner)")
            elif isinstance(value, dict) and value.get("draft"):
                warnings.append(f"[{section}] is marked draft = true (not yet confirmed by the owner)")
        for path, text in self._placeholder_fields(self.data, ""):
            warnings.append(f"{path} still has a placeholder: {text!r}")
        resumes = self.root / "resumes"
        files = sorted(p.name for p in resumes.iterdir() if p.is_file() and not p.name.startswith(".")) if resumes.is_dir() else []
        notes.append(f"resume/CV files: {', '.join(files) if files else 'none in resumes/'}")
        notes.append(f"hooks.md: {'present' if self.hooks.strip() else 'missing or empty'}")
        notes.append(f"citable sources: {len(self.sources)}")
        return errors, warnings, notes

    @classmethod
    def _placeholder_fields(cls, value, path):
        if isinstance(value, dict):
            for k, v in value.items():
                yield from cls._placeholder_fields(v, f"{path}.{k}" if path else k)
        elif isinstance(value, list):
            for i, v in enumerate(value, start=1):
                label = v.get("id", i) if isinstance(v, dict) else i
                yield from cls._placeholder_fields(v, f"{path}[{label}]")
        elif isinstance(value, str) and PLACEHOLDER.search(value):
            yield path, value
