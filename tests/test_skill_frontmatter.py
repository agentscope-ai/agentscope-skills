"""Validate machine-readable compatibility metadata in SKILL.md frontmatter.

A framework major-version migration (e.g. agentscope 1.x -> 2.0) can only be
checked mechanically if each framework-dependent SKILL.md declares, in
frontmatter, which framework range it targets and which version it was
verified against. Prose like "This skill supports AgentScope 2.x" is reliable
at migration time but is not *scannable* at the next one: a checker cannot
diff prose, only structured fields.

Rules enforced here:

1. Every skill listed in ``REQUIRES_COMPAT`` must carry a ``metadata.compat``
   block with both ``framework`` (a version range) and ``verified_against``
   (a concrete version that was actually exercised).
2. Any skill that declares one half of the compat pair must declare the other
   (a lone ``framework`` or a lone ``verified_against`` is a bug).
3. The parser itself is asserted against both present-field and missing-field
   fixtures, so a regression in the regex fails here rather than silently
   passing every skill.

Run: python -m unittest tests.test_skill_frontmatter -v
"""
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = REPO_ROOT / "skills"

# Skills whose docs target a specific framework release train. Add a name here
# when a skill starts depending on a framework whose majors move under it.
REQUIRES_COMPAT = frozenset({"agentscope-skill"})

FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---", re.DOTALL)
COMPAT_RE = re.compile(
    r"compat:\s*\n"
    r"\s*framework:\s*[\"']?(?P<framework>[^\"'\n]+)[\"']?\s*\n"
    r"\s*verified_against:\s*[\"']?(?P<verified>[^\"'\n]+)[\"']?"
)


def _frontmatter(skill_md: Path) -> str:
    text = skill_md.read_text(encoding="utf-8")
    match = FRONTMATTER_RE.match(text)
    return match.group(1) if match else ""


class CompatRegexTest(unittest.TestCase):
    """The parser must discriminate: real compat block vs missing vs partial."""

    def test_present_field_fixture_matches(self):
        fm = (
            "metadata:\n"
            '  version: "0.2.0"\n'
            "  compat:\n"
            '    framework: "agentscope>=2.0,<3.0"\n'
            '    verified_against: "2.0.8"\n'
        )
        match = COMPAT_RE.search(fm)
        self.assertIsNotNone(match)
        self.assertEqual(match.group("framework"), "agentscope>=2.0,<3.0")
        self.assertEqual(match.group("verified"), "2.0.8")

    def test_missing_field_fixture_does_not_match(self):
        fm = 'metadata:\n  version: "0.2.0"\n'
        self.assertIsNone(COMPAT_RE.search(fm))

    def test_partial_field_fixture_does_not_match(self):
        # framework without verified_against must fail the paired check, and
        # the regex itself must not treat it as a complete compat block.
        fm = (
            "metadata:\n"
            "  compat:\n"
            '    framework: "agentscope>=2.0,<3.0"\n'
        )
        self.assertIsNone(COMPAT_RE.search(fm))


class SkillFrontmatterCompatTest(unittest.TestCase):
    def test_required_skills_declare_full_compat(self):
        missing = []
        for name in sorted(REQUIRES_COMPAT):
            skill_md = SKILLS_DIR / name / "SKILL.md"
            if not skill_md.exists():
                missing.append(f"{name}/SKILL.md (file missing)")
                continue
            if not COMPAT_RE.search(_frontmatter(skill_md)):
                missing.append(f"{name}/SKILL.md (no complete compat block)")
        self.assertEqual(
            missing, [],
            "SKILL.md files without machine-readable compat metadata:\n  "
            + "\n  ".join(missing),
        )

    def test_compat_fields_are_paired_across_all_skills(self):
        # Global integrity rule: one half of the pair alone is a bug, whether
        # it was hand-edited away or partially added.
        broken = []
        for skill_md in sorted(SKILLS_DIR.glob("*/SKILL.md")):
            fm = _frontmatter(skill_md)
            has_framework = re.search(r"^\s*framework:", fm, re.MULTILINE) is not None
            has_verified = re.search(r"^\s*verified_against:", fm, re.MULTILINE) is not None
            if has_framework != has_verified:
                rel = skill_md.relative_to(REPO_ROOT)
                broken.append(f"{rel} (framework={has_framework}, verified_against={has_verified})")
        self.assertEqual(
            broken, [],
            "compat fields must be declared as a pair:\n  " + "\n  ".join(broken),
        )


if __name__ == "__main__":
    unittest.main()
