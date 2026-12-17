"""Compile proposals and round-trip generated drafts without a server."""
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from mcagent.draft import draft
from mcagent.job import AIR, LANTERN, MAX_PLACEMENTS, compile_job, load_job
from tools.check_plan import ROOT, SAMPLE, check, load_plan


class DraftTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name) / "new" / "job"

    def create(self, at, support="stone_bricks", block="lantern"):
        return draft(self.directory, "harbor", "old-town", "survey-0042", at, support, block)

    def test_round_trip_across_chunk_edges(self):
        job = self.create([-1, 67, -16])
        self.assertEqual(load_job(self.directory), job)
        self.assertEqual(job.target["chunks"], [-1, -2, 1, 0])
        self.assertEqual(job.target["y"], [66, 69])
        self.assertEqual(job.initial, {(-1, 66, -16): "minecraft:stone_bricks"})
        self.assertEqual(job.final[-1, 67, -16], LANTERN)
        plan = job.source["plan"]
        self.assertEqual(plan["limits"]["max_changed_blocks"], 1)
        self.assertEqual(check(plan), [("live", ["place"]), ("review", ["review"])])

    def test_solid_and_height_limit(self):
        job = self.create([15, 318, 0], "stone", "glass")
        self.assertEqual(job.target["chunks"], [0, -1, 2, 1])
        self.assertEqual(job.target["y"], [317, 320])
        self.assertEqual(job.final[15, 318, 0], "minecraft:glass")
        self.assertEqual(job.source["steps"][0]["desired"]["properties"], {})

    def test_invalid_input_leaves_no_draft(self):
        for args in (([0, 319, 0],), ([0, -64, 0],), ([True, 0, 0],), ([0, 1],),
                     ([30_000_000, 70, 0],), ([0, 70, 0], "air"),
                     ([0, 70, 0], "stone", "minecraft:glass"), ([0, 70, 0], "stone", "chest")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.create(*args)
            self.assertFalse(self.directory.exists())

    def test_never_overwrite_an_existing_directory(self):
        self.directory.mkdir(parents=True)
        with self.assertRaises(FileExistsError):
            self.create([0, 70, 0])
        path = self.directory / "plan.json"
        path.write_text("original", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            self.create([0, 70, 0])
        self.assertEqual(path.read_text(encoding="utf-8"), "original")
        self.assertFalse((self.directory / "steps.json").exists())


class JobTests(unittest.TestCase):
    def setUp(self):
        examples = ROOT / "examples" / "live"
        self.plan = load_plan(examples / "plan.json")
        self.steps = load_plan(examples / "steps.json")
        self.source = {"plan": self.plan, "steps": self.steps}

    def test_stack_and_six_neighbors(self):
        job = compile_job(self.source)
        self.assertEqual(self.steps[-1], load_plan(ROOT / "examples" / "lantern-proposal.json"))
        self.assertEqual(job.initial, {(20, 65, -30): "minecraft:stone", (24, 65, -30): "minecraft:stone"})
        base, cap = job.placements[:2]
        built = {**job.initial, base.position: base.desired}
        self.assertEqual(cap.expected(built), {
            (20, 66, -30): "minecraft:stone_bricks", (20, 67, -30): AIR, (20, 68, -30): AIR,
            (19, 67, -30): AIR, (21, 67, -30): AIR, (20, 67, -29): AIR, (20, 67, -31): AIR,
        })
        self.assertEqual(job.final[20, 67, -30], LANTERN)
        self.assertEqual(job.final[24, 67, -30], LANTERN)

    def test_reject_untrusted_or_malformed_steps(self):
        for change in (
            {"mode": "apply"}, {"server_id": "elsewhere"}, {"world_id": "other"},
            {"base_revision": "stale"}, {"dimension": "minecraft:the_nether"},
            {"task_id": "walk"}, {"step_id": "x\n"}, {"operation": "setblock"},
            {"expected": "minecraft:water"}, {"command": "say hello"},
            {"position": [20, 66, "-30"]}, {"position": [20, True, -30]},
            {"required_support": {"position": [20, 64, -30], "block": "minecraft:stone"}},
            {"required_support": {"position": [20, 65, -30], "block": "minecraft:stone run list"}},
            {"desired": {"block": "minecraft:stone destroy", "properties": {}}},
            {"desired": {"block": "minecraft:stone", "properties": {}, "nbt": {}}},
            {"desired": {"block": "minecraft:stone", "properties": {"extra": "true"}}},
            {"desired": {"block": "minecraft:lantern", "properties": {"hanging": "true"}}},
        ):
            source = deepcopy(self.source)
            source["steps"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                compile_job(source)

    def test_wrong_support_or_order(self):
        self.steps[0], self.steps[1] = self.steps[1], self.steps[0]
        with self.assertRaisesRegex(ValueError, "support first"):
            compile_job(self.source)
        self.steps[0], self.steps[1] = self.steps[1], self.steps[0]
        self.steps[1]["required_support"]["block"] = "minecraft:stone"
        with self.assertRaisesRegex(ValueError, "support first"):
            compile_job(self.source)

    def test_position_and_ids_must_be_unique(self):
        self.steps[2]["step_id"] = self.steps[0]["step_id"]
        with self.assertRaisesRegex(ValueError, "duplicate step"):
            compile_job(self.source)
        self.steps[2] = {**self.steps[0], "step_id": "another-base"}
        with self.assertRaisesRegex(ValueError, "duplicate placement"):
            compile_job(self.source)

    def test_neighbor_outside_parcel(self):
        self.steps[0]["position"][0] = self.steps[0]["required_support"]["position"][0] = 16
        with self.assertRaisesRegex(ValueError, "neighbor"):
            compile_job(self.source)

    def test_protected_and_offline_writers_blocked(self):
        self.plan["target"]["protected_chunks"] = [[1, -2, 2, -1]]
        with self.assertRaisesRegex(ValueError, "protected"):
            compile_job(self.source)
        with self.assertRaisesRegex(ValueError, "independent live"):
            compile_job({"plan": load_plan(SAMPLE), "steps": self.steps})

    def test_job_and_task_budgets(self):
        for steps in ([], [self.steps[0]] * (MAX_PLACEMENTS + 1)):
            with self.assertRaisesRegex(ValueError, "placement proposals"):
                compile_job({"plan": self.plan, "steps": steps})
        self.plan["tasks"][0]["block_budget"] = 3
        with self.assertRaisesRegex(ValueError, "over budget"):
            compile_job(self.source)
