import json
import unittest

from tools.check_plan import (SAMPLE, SCHEMA, VALIDATOR, check, load_plan,
                              overlaps, unique_keys)


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.plan = load_plan(SAMPLE)
        self.tasks = self.plan["tasks"]
        self.target = self.plan["target"]

    def invalid(self, reason):
        with self.assertRaisesRegex(ValueError, reason):
            check(self.plan)

    def test_sample(self):
        VALIDATOR.check_schema(SCHEMA)
        self.assertEqual(check(self.plan), [
            ("offline", ["quay"]), ("live", ["lamps", "market"]), ("review", ["walk"])
        ])

    def test_width_and_input_order(self):
        self.plan["limits"]["max_parallel"] = 1
        self.tasks.reverse()
        self.assertEqual(check(self.plan)[1:3], [("live", ["lamps"]), ("live", ["market"])])

    def test_adjacent_chunks(self):
        self.assertFalse(overlaps([-2, -1, 0, 2], [0, -1, 1, 2]))
        self.assertTrue(overlaps([-2, -1, 0, 2], [-1, 1, 1, 2]))

    def test_duplicate_keys(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            json.loads('{"id":"one","id":"two"}', object_pairs_hook=unique_keys)

    def test_duplicate_ids(self):
        self.tasks[1]["id"] = "quay"
        self.invalid("duplicate task")

    def test_missing(self):
        self.tasks[1]["depends_on"] = ["unknown"]
        self.invalid("missing dependency")

    def test_cycle(self):
        self.tasks[1]["depends_on"] = ["lamps"]
        self.tasks[2]["depends_on"] = ["market"]
        self.invalid("cycle")

    def test_later_stage(self):
        self.tasks[0]["depends_on"] = ["market"]
        self.invalid("later stage")

    def test_overlap_requires_dependency(self):
        self.tasks[1]["chunks"][2] = 2
        self.invalid("overlapping")
        self.tasks[2]["depends_on"] = ["market"]
        self.assertEqual(len(check(self.plan)), 4)

    def test_protected(self):
        self.tasks[0]["chunks"][3] = 0
        self.invalid("protected")

    def test_empty(self):
        self.tasks[0]["chunks"][2] = -5
        self.invalid("empty")

    def test_outside(self):
        self.tasks[0]["chunks"][0] = -7
        self.invalid("outside target")

    def test_negative_center(self):
        self.plan["radius_chunks"] = 6
        self.plan["center"]["x"] = -17
        self.invalid("project radius")

    def test_height(self):
        self.target["y"] = [71, 70]
        self.invalid("height")

    def test_budget(self):
        self.plan["limits"]["max_changed_blocks"] = 10319
        self.invalid("budget")

    def test_missing_review(self):
        self.tasks.pop()
        self.invalid("final review")

    def test_partial_review(self):
        self.tasks[-1]["depends_on"] = ["market"]
        self.invalid("every writer")

    def test_review_area(self):
        self.tasks[-1]["chunks"][2] = 4
        self.invalid("cover")

    def test_review_must_be_read_only(self):
        self.tasks[-1]["block_budget"] = 1
        self.invalid("oneOf")

    def test_wrong_role(self):
        self.tasks[0]["role"] = "mc_verify"
        self.invalid("oneOf")

    def test_mode_cannot_authorize_writes(self):
        self.plan["mode"] = "apply"
        self.invalid("const")

    def test_unknown_field(self):
        self.plan["command"] = "anything"
        self.invalid("additionalProperties")
