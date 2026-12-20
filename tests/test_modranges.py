"""Loader-specific dependency constraints, using synthetic version strings."""
import unittest

from mcagent.modranges import match_version


class ModRangeTests(unittest.TestCase):
    def test_fabric_numeric_order_and_conjunction(self):
        for actual, condition, expected in (
            ("1.21.10", ">=1.21.9 <1.22", True),
            ("1.21.10", ">=1.21 <=1.21.9", False),
            ("26.1", "26.1.0", True),
            ("26.1.1", "26.1", False),
            ("1.0.0.3", ">1.0.0.2", True),
            ("1.0.0+build.23", "=1.0.0+build.24", True),
            ("alpha-build", "=alpha-build", True),
            ("alpha-build", "beta-build", False),
            ("release", "*", True),
            ("0.16.9", ">=0.16.10", False),
            ("21", ">=17", True),
        ):
            with self.subTest(actual=actual, condition=condition):
                self.assertIs(match_version(actual, condition), expected)

    def test_fabric_prereleases_and_wildcards(self):
        self.assertTrue(match_version("26.1-rc.10", ">26.1-rc.2 <26.1"))
        self.assertIs(match_version("26.1-rc.02", "=26.1-rc.2"), False)
        self.assertTrue(match_version("2.1-2", ">=2.1- <2.1-alpha"))
        self.assertTrue(match_version("1.20-rc.1", "1.20.x"))
        self.assertTrue(match_version("1.20.1", "=1.20.x"))
        self.assertTrue(match_version("1.20.4", "1.X.*"))
        self.assertIs(match_version("26.1", "26.2.*"), False)
        self.assertTrue(match_version("0.18", "^0.14.2"))
        self.assertIs(match_version("1.0-alpha", "^0.14.2"), False)
        self.assertTrue(match_version("1.21.11", "~1.21"))
        self.assertIs(match_version("1.22-beta", "~1.21"), False)

    def test_quilt_native_predicates(self):
        self.assertTrue(match_version("1.5", "1.2", quilt=True))
        self.assertIs(match_version("1.5", "=1.2", quilt=True), False)
        self.assertIs(match_version("2.0", "^1.2", quilt=True), False)
        self.assertTrue(match_version("1.21.1", "1.21.x", quilt=True))
        self.assertTrue(match_version("1.22-beta", "~1.21", quilt=True))
        self.assertIsNone(match_version("1.21", ">=1.19 <1.22", quilt=True))

    def test_maven_intervals_and_unions(self):
        for actual, condition, expected in (
            ("47.3.0", "[47,)", True),
            ("26.1.2", "[26.1,26.2)", True),
            ("26.2", "[26.1,26.2)", False),
            ("26.2", "(26.1, 26.2]", True),
            ("1.2", "[1.2.0]", True),
            ("1.2", "[1.2.3]", False),
            ("1.2", "1.2.3", True),
            ("1.0", "(,1.0], [1.2,)", True),
            ("1.1", "(,1.1),(1.1,)", False),
            ("1.2", "(,1.1),[1.2,)", True),
            ("1.7", "[1.2],[1.7],[2,)", True),
            ("21.1.35-beta", "[21.1,21.2)", True),
            ("1.0-RC1", "[1.0,)", False),
            ("1.0-final", "[1]", True),
            ("1.0-sp", "(1,)", True),
        ):
            with self.subTest(actual=actual, condition=condition):
                self.assertIs(match_version(actual, condition, maven=True), expected)

    def test_malformed_or_unhandled_conditions_return_unknown(self):
        for condition in ("", "   ", ">= 1", "<1.20 || >1.21", "1.x.3", ">=1.*", "foo!",
                          "${minecraft_version}", "[1.0,)", "1" * 513, {}, None):
            with self.subTest(condition=condition):
                self.assertIsNone(match_version("1.20", condition))
        for condition in ("[2,1]", "[1", "(1)", "[]", "(1,1]", "[1,2),[1,3)", "[1],",
                          "[1],junk", "[1,2,3]", "[1.*]", "[2,+)", ">=1"):
            with self.subTest(condition=condition):
                self.assertIsNone(match_version("1", condition, maven=True))
        self.assertIsNone(match_version("custom", ">=1"))
        self.assertIsNone(match_version("1.0+opaque", "[1,)", maven=True))
        self.assertIsNone(match_version("2" * 257, ">=1"))
        self.assertIsNone(match_version(None, "*"))
