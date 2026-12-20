"""Cross-check the example handoffs, role definitions and documentation."""
import json
import re
import tomllib
import unittest
from html.parser import HTMLParser

from mcagent.modpack import MANIFESTS, MODRINTH_LOADERS
from mcagent.profiles import DIFFICULTIES
from mcagent.versions import RELEASES
from mcagent.world import generator
from tools.check_plan import ROOT, SAMPLE, check, load_plan, unique_keys


class MapExamples(HTMLParser):
    """Collect server choices and JSON text independently of inline highlighting."""
    def __init__(self):
        super().__init__()
        self.choices = []
        self.profiles = []
        self.fields = {}
        self.features = []
        self.difficulties = []
        self.in_difficulty = False
        self.version_fields = []
        self.snippets = []
        self.capture = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "input" and attrs.get("type") == "radio" and attrs.get("name") == "server-type":
            self.choices.append((attrs.get("value"), "checked" in attrs))
        if tag == "input" and attrs.get("name") in ("seed", "size", "backup_hours"):
            self.fields[attrs["name"]] = attrs
        if tag == "input" and attrs.get("name") == "features" and attrs.get("type") == "checkbox":
            self.features.append(attrs.get("value"))
        if tag == "select":
            self.in_difficulty = attrs.get("name") == "difficulty"
        if tag == "option" and self.in_difficulty:
            self.difficulties.append(attrs.get("value"))
        if "profile-info" in attrs.get("class", "").split():
            self.profiles.append((attrs.get("data-type"), attrs.get("data-file")))
        if tag in ("code", "template") and "data-example" in attrs:
            self.capture = tag
            self.snippets.append((attrs["data-example"], []))
        if self.capture and attrs.get("id") == "map-version":
            kind, pieces = self.snippets[-1]
            self.version_fields.append((kind, len(pieces)))

    def handle_data(self, data):
        if self.capture:
            self.snippets[-1][1].append(data)

    def handle_endtag(self, tag):
        if tag == "select":
            self.in_difficulty = False
        if tag == self.capture:
            self.capture = None


class BundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = load_plan(SAMPLE)
        cls.examples = ROOT / "examples"

    def test_role_files(self):
        roles = set()
        for path in (ROOT / ".codex" / "agents").glob("*.toml"):
            definition = path.read_text(encoding="utf-8")
            agent = tomllib.loads(definition)
            self.assertEqual(set(agent), {"name", "description", "developer_instructions"})
            self.assertEqual(agent["name"], path.stem)
            self.assertTrue(agent["description"].strip())
            self.assertTrue(agent["developer_instructions"].strip())
            roles.add(agent["name"])
        self.assertEqual(roles, {"mc_plan", "mc_ops", "mc_world", "mc_detail", "mc_verify", "mc_care"})
        self.assertTrue({task["role"] for task in self.plan["tasks"]} <= roles)

    def test_documented_release_table_matches_pins(self):
        guide = (ROOT / "docs/server-provisioning.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| \[?([\d.]+)\S* \| (\d+) \| (\d+) \| (\d+) \| (.+) \|$", guide, re.M)
        self.assertCountEqual([row[0] for row in rows], RELEASES.keys())
        for version, java, data, protocol, support in rows:
            with self.subTest(version=version):
                profile = RELEASES[version]
                self.assertEqual((int(java), int(data), int(protocol)),
                                 (profile.java, profile.data_version, profile.protocol))
                self.assertNotIn("unsupported", support.lower())

    def test_homepage_versions_match_java_minimums(self):
        page = (ROOT / "index.html").read_text(encoding="utf-8")
        groups = re.findall(r'<strong id="java(\d+)">Java (\d+)\+</strong>\s*'
                            r'<ul aria-labelledby="java\1">(.*?)</ul>', page, re.S)
        versions = []
        for group, minimum, items in groups:
            self.assertEqual(group, minimum)
            for version in re.findall(r"<li>([^<]+)</li>", items):
                self.assertEqual(RELEASES[version].java, int(minimum), version)
                versions.append(version)
        self.assertCountEqual(versions, RELEASES.keys())

    def test_homepage_server_choices_match_example_files(self):
        files = {kind: f"{kind}.json" for kind in ("city", "village", "survival", "quest")}
        page = MapExamples()
        page.feed((ROOT / "index.html").read_text(encoding="utf-8"))
        page.close()
        self.assertCountEqual(page.choices, [(kind, kind == "city") for kind in files])
        self.assertCountEqual(page.profiles, files.items())
        self.assertCountEqual([kind for kind, _ in page.snippets], files.keys())
        self.assertCountEqual([kind for kind, _ in page.version_fields], files.keys())
        version_fields = dict(page.version_fields)
        initial_version = load_plan(self.examples / "city.json")["minecraft_version"]
        self.assertIn(initial_version, RELEASES)
        for kind, pieces in page.snippets:
            with self.subTest(kind=kind):
                shown = json.loads("".join(pieces), object_pairs_hook=unique_keys)
                self.assertEqual(shown, generator.specification(self.examples / files[kind]))
                self.assertEqual(shown["minecraft_version"], initial_version)
                for version in RELEASES:
                    pieces[version_fields[kind]] = json.dumps(version)
                    self.assertEqual(json.loads("".join(pieces)), {**shown, "minecraft_version": version})

    def test_map_editor_matches_deployment_settings(self):
        page = MapExamples()
        page.feed((ROOT / "index.html").read_text(encoding="utf-8"))
        page.close()
        # A browser number input would round large signed 64-bit seeds.
        self.assertEqual(page.fields["seed"]["type"], "text")
        self.assertCountEqual(page.difficulties, DIFFICULTIES)
        self.assertCountEqual(page.features, generator.FEATURES)
        for name, limits in (("size", (128, 4096, 32)), ("backup_hours", (1, 168, 1))):
            control = page.fields[name]
            self.assertEqual(control["type"], "number")
            self.assertEqual(tuple(int(control[key]) for key in ("min", "max", "step")), limits)
        for kind in ("city", "village"):
            defaults = generator.specification(self.examples / f"{kind}.json")
            # The order of checked controls participates in the approval digest.
            self.assertEqual([f for f in page.features if f in defaults["features"]], defaults["features"])
        for kind in ("city", "village", "quest"):
            spec = generator.specification(self.examples / f"{kind}.json")
            self.assertEqual(spec["protected_chunks"], [[-1, -1, 1, 1]])
            self.assertEqual(generator.design(spec)["chunks"], (spec["size"] // 16) ** 2 - 4)

    def test_homepage_marks_match_offline_pack_inspection(self):
        page = (ROOT / "index.html").read_text(encoding="utf-8")
        images = re.findall(r'<img [^>]*src="(assets/logos/[^"]+)"', page)
        expected = set(MANIFESTS.values()) | set(MODRINTH_LOADERS.values())
        self.assertCountEqual([(ROOT / src).stem for src in images], expected)
        for src in images:
            self.assertTrue((ROOT / src).is_file(), src)

    def test_village_map(self):
        village = generator.specification(self.examples / "village.json")
        self.assertEqual(village["size"], 128)
        self.assertEqual(set(village["features"]), {"roads", "houses", "market"})
        preview = generator.design(village)
        self.assertEqual((preview["chunks"], preview["protected"]), (60, 4))

    def test_server_plans(self):
        for profile in ("survival", "quest"):
            with self.subTest(profile=profile):
                plan = load_plan(self.examples / f"{profile}-plan.json")
                self.assertEqual(plan["server_type"], profile)
                self.assertEqual([stage for stage, _ in check(plan)], ["live", "review"])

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
            # GitHub treats pairs of unescaped range markers as strikethrough.
            prose = re.sub(r"```.*?```|`[^`]*`", "", content, flags=re.S)
            self.assertNotRegex(prose, r"\d~\d")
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
