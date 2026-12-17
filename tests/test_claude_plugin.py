"""Tests for the Claude Code plugin marketplace in this repository.

The repository is a marketplace for the 'fragalysis-skills' plugin.
Teammates add it with '/plugin marketplace add xchem/fragalysis-stack'.

Run with: python3 -m unittest discover -s tests
"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"
PLUGIN_NAME = "fragalysis-skills"
PLUGIN_DIR = ROOT / "plugins" / PLUGIN_NAME
GUIDE = PLUGIN_DIR / "docs" / "release-skills-guide.md"

EXPECTED_SKILLS = {
    "check-release-coverage",
    "check-release-ticket",
    "finalise-release",
    "release-security",
    "release-staging",
    "release-the-stack",
}

# This repository is public. Internal infrastructure details must stay
# in the private InformaticsMatters/claude-skills repository.
PRIVATE_MARKERS = (
    "informaticsmatters.co.uk",
    "get-rancher-kubeconfigs",
    "nw-xch-",
)

PLUGIN_ROOT_REF = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+)")


def _load_json(path):
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def _frontmatter(path):
    text = path.read_text(encoding="utf-8")
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    return match.group(1) if match else ""


def _plugin_text_files():
    for path in PLUGIN_DIR.rglob("*"):
        if path.is_file() and path.suffix in (".md", ".py", ".sh", ".json"):
            yield path


class MarketplaceTest(unittest.TestCase):

    def test_marketplace_lists_the_plugin(self):
        marketplace = _load_json(MARKETPLACE)
        names = [plugin["name"] for plugin in marketplace["plugins"]]
        self.assertEqual(names, [PLUGIN_NAME])

    def test_plugin_source_exists(self):
        entry = _load_json(MARKETPLACE)["plugins"][0]
        self.assertEqual(entry["source"], f"./plugins/{PLUGIN_NAME}")
        self.assertTrue((ROOT / entry["source"]).is_dir())

    def test_versions_match(self):
        entry = _load_json(MARKETPLACE)["plugins"][0]
        plugin = _load_json(PLUGIN_DIR / ".claude-plugin" / "plugin.json")
        self.assertEqual(plugin["name"], PLUGIN_NAME)
        self.assertEqual(entry["version"], plugin["version"])

    def test_only_manifests_in_claude_plugin_dirs(self):
        for directory in ROOT.rglob(".claude-plugin"):
            for path in directory.iterdir():
                self.assertEqual(path.suffix, ".json", path)


class PluginContentTest(unittest.TestCase):

    def test_expected_skills_present(self):
        skills = {path.name for path in (PLUGIN_DIR / "skills").iterdir()
                  if path.is_dir()}
        self.assertEqual(skills, EXPECTED_SKILLS)

    def test_skill_frontmatter_names_match_folders(self):
        for name in EXPECTED_SKILLS:
            frontmatter = _frontmatter(PLUGIN_DIR / "skills" / name / "SKILL.md")
            self.assertIn(f"name: {name}\n", frontmatter + "\n", name)
            self.assertIn("description:", frontmatter, name)

    def test_release_checker_agent_present(self):
        agent = PLUGIN_DIR / "agents" / "release-checker.md"
        self.assertIn("name: release-checker", _frontmatter(agent))

    def test_plugin_root_references_exist(self):
        for path in PLUGIN_DIR.rglob("*.md"):
            text = path.read_text(encoding="utf-8")
            for relative in PLUGIN_ROOT_REF.findall(text):
                target = PLUGIN_DIR / relative.rstrip(".")
                self.assertTrue(target.exists(), f"{path}: {relative}")

    def test_no_private_infrastructure_details(self):
        for path in _plugin_text_files():
            text = path.read_text(encoding="utf-8")
            for marker in PRIVATE_MARKERS:
                self.assertNotIn(marker, text, f"{path}: {marker}")


class ReleaseStagingSkillTest(unittest.TestCase):
    """The back-merge and the step numbers of the release-staging skill."""

    def setUp(self):
        skill = PLUGIN_DIR / "skills" / "release-staging" / "SKILL.md"
        self.text = skill.read_text(encoding="utf-8")
        self.steps = re.findall(r"^### (\d+)\. (.+)$", self.text, re.MULTILINE)

    def test_steps_are_numbered_in_order(self):
        numbers = [int(number) for number, _ in self.steps]
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)))

    def test_step_references_exist(self):
        last = len(self.steps)
        for number in re.findall(r"\bstep (\d+)", self.text, re.IGNORECASE):
            self.assertLessEqual(int(number), last)

    def test_back_merge_is_before_the_release_pull_request(self):
        back_merge = self.text.find("--base staging --head production")
        release = self.text.find("--base production --head staging \\")
        self.assertGreater(back_merge, 0)
        self.assertGreater(release, back_merge)

    def test_no_merge_command_deletes_a_branch(self):
        merges = re.findall(r"^gh pr merge .*(?:\\\n.*)*", self.text, re.MULTILINE)
        self.assertEqual(len(merges), 2)
        for merge in merges:
            self.assertIn("--merge", merge)
            self.assertNotIn("--delete-branch", merge)


class ReleaseSkillsGuideTest(unittest.TestCase):

    def test_guide_present(self):
        self.assertTrue(GUIDE.is_file(), GUIDE)

    def test_guide_describes_every_skill(self):
        text = GUIDE.read_text(encoding="utf-8")
        for name in EXPECTED_SKILLS:
            self.assertIn(f"### `{name}`", text, name)

    def test_guide_names_the_plugin_version(self):
        plugin = _load_json(PLUGIN_DIR / ".claude-plugin" / "plugin.json")
        text = GUIDE.read_text(encoding="utf-8")
        self.assertIn(f"{PLUGIN_NAME} {plugin['version']}", text)

    def test_plugin_readme_links_to_the_guide(self):
        readme = (PLUGIN_DIR / "README.md").read_text(encoding="utf-8")
        self.assertIn("(docs/release-skills-guide.md)", readme)


if __name__ == "__main__":
    unittest.main()
