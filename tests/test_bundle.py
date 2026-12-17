"""Cross-check the example handoffs, role definitions and documentation."""
import json
import re
import tomllib
import unittest

from tools.check_plan import ROOT, SAMPLE, load_plan


class BundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = load_plan(SAMPLE)
        cls.examples = ROOT / "examples"

    def test_role_files(self):
        roles = set()
        for path in (self.examples / "codex/agents").glob("*.toml"):
            project_role = ROOT / ".codex" / "agents" / path.name
            definition = project_role.read_text(encoding="utf-8")
            self.assertEqual(definition, path.read_text(encoding="utf-8"), path.name)
            agent = tomllib.loads(definition)
            self.assertEqual(set(agent), {"name", "description", "developer_instructions"})
            self.assertEqual(agent["name"], path.stem)
            self.assertTrue(agent["description"].strip())
            self.assertTrue(agent["developer_instructions"].strip())
            roles.add(agent["name"])
        self.assertEqual(roles, {"mc_plan", "mc_ops", "mc_world", "mc_detail", "mc_verify", "mc_care"})
        self.assertTrue({task["role"] for task in self.plan["tasks"]} <= roles)

    def test_held_inventory(self):
        record = load_plan(self.examples / "release-record.json")
        self.assertEqual(record["status"], "held")
        self.assertIsNone(record["decision_ref"])
        for key in ("server_id", "world_id", "base_revision"):
            self.assertEqual(record[key], self.plan["target"][key])
        self.assertEqual(record["world"]["dimension"], self.plan["target"]["dimension"])

    def test_lantern_proposal(self):
        proposal = load_plan(self.examples / "lantern-proposal.json")
        self.assertEqual(proposal["mode"], "plan-only")
        for key in ("server_id", "world_id", "dimension", "base_revision"):
            self.assertEqual(proposal[key], self.plan["target"][key])
        task = next(t for t in self.plan["tasks"] if t["id"] == proposal["task_id"])
        self.assertEqual(task["stage"], "live")
        x0, z0, x1, z1 = task["chunks"]
        y0, y1 = self.plan["target"]["y"]
        x, y, z = proposal["position"]
        self.assertEqual(proposal["required_support"]["position"], [x, y - 1, z])
        self.assertTrue(x0 <= x // 16 < x1 and z0 <= z // 16 < z1)
        self.assertTrue(y0 <= y - 1 < y < y1)

    def test_local_links_and_examples(self):
        for path in ROOT.glob("*.md"):
            self.check_markdown(path)
        for folder in ("docs", "assets", "examples", ".agents/skills"):
            for path in (ROOT / folder).rglob("*.md"):
                self.check_markdown(path)

    def check_markdown(self, path):
        content = path.read_text(encoding="utf-8")
        with self.subTest(path=path.relative_to(ROOT)):
            self.assertNotIn("\u2014", content)
            self.assertEqual(content.count("```") % 2, 0)
            for snippet in re.findall(r"```json\n(.*?)```", content, re.S):
                json.loads(snippet)
            for destination in re.findall(r"\]\(([^)]+)\)", content):
                if destination.startswith(("https://", "http://")):
                    continue
                name, _, anchor = destination.partition("#")
                target = (path.parent / name).resolve() if name else path
                self.assertTrue(target.is_relative_to(ROOT) and target.exists(), destination)
                if anchor:
                    headings = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.M)
                    self.assertIn(anchor, [h.lower().replace(" ", "-") for h in headings])
