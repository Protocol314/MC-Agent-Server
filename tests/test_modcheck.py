"""All JARs are tiny synthetic ZIPs containing metadata only."""
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from mcagent import modcheck


def archive(entries):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as jar:
        for name, value in entries.items():
            jar.writestr(name, json.dumps(value) if isinstance(value, dict) else value)
    return data.getvalue()


def fabric(mod, **fields):
    return {"schemaVersion": 1, "id": mod, "version": "1.0.0", **fields}


def quilt(mod, **fields):
    return {"schema_version": 1, "quilt_loader": {"group": "test", "id": mod, "version": "1.0", **fields}}


class ModCheckTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("socket.create_connection", side_effect=AssertionError))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError))

    def jar(self, name, entries):
        path = self.folder / (name + ".jar")
        path.write_bytes(archive(entries))
        return path

    def check(self, loader="fabric", version="0.16.9", game="1.20.1", java=17):
        report = modcheck.check_mods(self.folder, loader, version, game, java)
        self.assertFalse(report["runtime_verified"])
        self.assertNotIn(str(self.folder), str(report))
        return report

    def test_fabric_aliases_alternatives_and_nested_mod(self):
        lib = fabric("inner", provides=["alias"], depends={"java": ">=17"})
        app = fabric("app", depends={"minecraft": ["1.19.4", "1.20.x"], "fabricloader": ">=0.16",
                                     "alias": "^1.0.0"}, jars=[{"file": "META-INF/jars/inner.jar"}])
        self.jar("app", {"fabric.mod.json": app, "META-INF/jars/inner.jar": archive({"fabric.mod.json": lib})})
        report = self.check()
        self.assertEqual(report["blockers"] + report["warnings"], [])
        self.assertEqual([mod["id"] for mod in report["mods"]], ["app", "inner"])
        self.assertIn("java version mismatch", str(self.check(java=11)["blockers"]))
        self.assertIn("java version constraint", str(self.check(java=None)["warnings"]))
        self.assertIn("minecraft version mismatch", str(self.check(game="1.21")["blockers"]))
        self.assertIn("fabricloader version mismatch", str(self.check(version="0.13")["blockers"]))

    def test_fabric_adapter_chain_checks_transitive_rules_and_caps_fourth_level(self):
        inner = {"fabric.mod.json": fabric("provider", depends={"java": ">=25"})}
        target = "provider"
        for name in ("library", "adapter", "outer"):
            inner = {"fabric.mod.json": fabric(name, jars=[{"file": "nested.jar"}], depends={target: "*"}),
                     "nested.jar": archive(inner)}
            target = name
        self.jar("outer", inner)
        self.assertEqual(self.check(java=25)["blockers"], [])
        self.assertIn("provider: java version mismatch", str(self.check(java=21)["blockers"]))
        self.jar("outer", {"fabric.mod.json": fabric("wrapper", jars=[{"file": "nested.jar"}]),
                           "nested.jar": archive(inner)})
        self.assertIn("oversized JAR metadata", str(self.check(java=25)["blockers"]))

    def test_fabric_selects_children_of_compatible_adapters_in_either_order(self):
        def branch(adapter, game, version, alias):
            lib = fabric("shared", version=version, provides=[alias])
            meta = fabric(adapter, depends={"minecraft": game}, jars=[{"file": "lib.jar"}])
            return archive({"fabric.mod.json": meta, "lib.jar": archive({"fabric.mod.json": lib})})

        # The sanitized display labels intentionally collide. Only the parent index distinguishes the copies.
        branches = {"old/adapter.jar": branch("legacy", "<26", "1.0", "retired"),
                    "new/adapter.jar": branch("current", ">=26.4", "2.0", "available")}
        for names in (list(branches), list(reversed(branches))):
            with self.subTest(first=names[0]):
                outer = fabric("outer", depends={"available": "2.0"}, jars=[{"file": n} for n in names])
                self.jar("outer", {"fabric.mod.json": outer, **branches})
                result = self.check(game="26.4.1", version="0.20.1", java=25)
                self.assertFalse(result["warnings"] or result["blockers"])
                self.assertEqual({m["id"]: m["version"] for m in result["mods"]},
                                 {"outer": "1.0.0", "current": "1.0.0", "shared": "2.0"})
                self.assertEqual([(m["id"], m["reason"]) for m in result["inactive_mods"]],
                                 [("legacy", "minecraft outside required range"), ("shared", "inactive parent")])
        self.jar("consumer", {"fabric.mod.json": fabric("consumer", depends={"retired": "*", "legacy": "*"})})
        result = self.check(game="26.4", version="0.20.1", java=25)
        self.assertEqual(result["blockers"], ["consumer: missing required dependency retired",
                                             "consumer: missing required dependency legacy"])

    def test_only_definite_fabric_restrictions_exclude_a_nested_provider(self):
        entries = {"old.jar": fabric("old", depends={"fabricloader": "<0.15"}),
                   "break.jar": fabric("broken", breaks={"minecraft": ["1.19", "1.20.x"]}),
                   "future.jar": fabric("future", breaks={"fabricloader": ">=0.15"}),
                   "unclear.jar": fabric("unclear", depends={"minecraft": ">=1 || <3"}),
                   "active.jar": fabric("active", recommends={"permissions": "*"}, conflicts={"minecraft": "*"})}
        outer = fabric("outer", jars=[{"file": name} for name in entries])
        self.jar("outer", {"fabric.mod.json": outer,
                           **{name: archive({"fabric.mod.json": meta}) for name, meta in entries.items()}})
        result = self.check()
        self.assertEqual({m["id"] for m in result["inactive_mods"]}, {"old", "broken", "future"})
        self.assertIn("unclear: minecraft version constraint not checked", str(result["warnings"]))
        self.assertIn("missing recommended dependency permissions", str(result["warnings"]))
        self.assertIn("discouraged with minecraft", str(result["warnings"]))
        self.assertFalse(result["blockers"])
        self.assertFalse(self.check("quilt", "0.25.0")["inactive_mods"])

    def test_eligible_duplicates_remain_ambiguous_and_invalid_inactive_archives_still_fail(self):
        for name, version in (("left", "1.0"), ("right", "2.0")):
            outer = fabric(name, jars=[{"file": "lib.jar"}])
            inner = fabric("shared", version=version)
            self.jar(name, {"fabric.mod.json": outer, "lib.jar": archive({"fabric.mod.json": inner})})
        report = self.check()
        self.assertIn("multiple embedded candidates", str(report["warnings"]))
        self.assertIsNone(next(mod["version"] for mod in report["mods"] if mod["id"] == "shared"))
        outer = fabric("app", jars=[{"file": "old.jar"}])
        old = fabric("legacy", depends={"minecraft": "<1.19"}, jars=[{"file": "missing.jar"}])
        self.jar("app", {"fabric.mod.json": outer, "old.jar": archive({"fabric.mod.json": old})})
        self.assertIn("app.jar: invalid", str(self.check()["blockers"]))

    def test_different_parent_contents_make_descendant_alias_uncertain_in_both_orders(self):
        child = archive({"fabric.mod.json": fabric("child", provides=["child_api"])})
        parent = fabric("parent", jars=[{"file": "child.jar"}])
        copies = {"one.jar": archive({"fabric.mod.json": parent, "child.jar": child}),
                  "two.jar": archive({"fabric.mod.json": fabric("parent")})}
        for names in (list(copies), list(reversed(copies))):
            outer = fabric("outer", depends={"child_api": "1.0.0"}, jars=[{"file": n} for n in names])
            self.jar("outer", {"fabric.mod.json": outer, **copies})
            report = self.check()
            self.assertIn("parent: multiple embedded candidates", str(report["warnings"]))
            self.assertIn("child_api version constraint not checked", str(report["warnings"]))
            self.assertIsNone(next(m["version"] for m in report["mods"] if m["id"] == "child"))
        self.jar("other", {"fabric.mod.json": fabric("other", jars=[{"file": "child.jar"}]), "child.jar": child})
        report = self.check()
        self.assertEqual(next(m["version"] for m in report["mods"] if m["id"] == "child"), "1.0.0")

    def test_required_embedded_provider_needs_its_only_parent_but_not_every_copy(self):
        child = archive({"fabric.mod.json": fabric("provider", provides=["needed"])})
        adapter = fabric("adapter", jars=[{"file": "child.jar"}], depends={"required_lib": "*"})
        outer = fabric("outer", jars=[{"file": "adapter.jar"}], depends={"needed": "*"})
        self.jar("outer", {"fabric.mod.json": outer, "adapter.jar": archive(
            {"fabric.mod.json": adapter, "child.jar": child})})
        self.assertEqual(self.check()["blockers"], ["adapter: missing required dependency required_lib"])
        self.jar("other", {"fabric.mod.json": fabric("other", jars=[{"file": "child.jar"}]), "child.jar": child})
        result = self.check()
        self.assertFalse(result["blockers"])
        self.assertIn("adapter (optional embedded mod)", str(result["warnings"]))
        self.assertNotIn("multiple embedded candidates", str(result["warnings"]))

    def test_shadowed_fabric_parent_cannot_provide_descendants(self):
        child = archive({"fabric.mod.json": fabric("child")})
        lib = fabric("library", jars=[{"file": "child.jar"}])
        outer = fabric("outer", depends={"child": "*"}, jars=[{"file": "lib.jar"}])
        self.jar("outer", {"fabric.mod.json": outer, "lib.jar": archive({"fabric.mod.json": lib, "child.jar": child})})
        self.jar("direct", {"fabric.mod.json": fabric("library")})
        report = self.check()
        self.assertEqual(report["blockers"], ["outer: missing required dependency child"])
        self.assertEqual([m["reason"] for m in report["inactive_mods"]],
                         ["provided by direct JAR", "inactive parent"])

    def test_empty_directory_is_not_a_successful_check(self):
        self.assertIn("no JARs", str(self.check()["blockers"]))

    def test_nested_fabric_java_requirement_only_blocks_if_required(self):
        inner = archive({"fabric.mod.json": fabric("extra", depends={"java": ">=22"})})
        parent = fabric("parent", jars=[{"file": "extra.jar"}])
        self.jar("parent", {"fabric.mod.json": parent, "extra.jar": inner})
        result = self.check(java=21)
        self.assertEqual(result["blockers"], [])
        self.assertIn("optional embedded mod", str(result["warnings"]))
        self.jar("app", {"fabric.mod.json": fabric("app", depends={"extra": "*"})})
        self.assertIn("java version mismatch", str(self.check(java=21)["blockers"]))

    def test_direct_jar_shadows_embedded_rules_and_aliases(self):
        lib = fabric("library", provides=["old_api"], depends={"retired": "*"})
        parent = fabric("parent", depends={"old_api": "*"}, jars=[{"file": "old.jar"}])
        self.jar("parent", {"fabric.mod.json": parent, "old.jar": archive({"fabric.mod.json": lib})})
        self.jar("new", {"fabric.mod.json": fabric("library", version="2.0.0")})
        self.assertEqual(self.check()["blockers"], ["parent: missing required dependency old_api"])

    def test_fabric_relationship_severity_and_unknown_range(self):
        self.jar("core", {"fabric.mod.json": fabric("core")})
        app = fabric("app", depends={"missing": "*", "core": [">2", ">=1 || <3"]},
                     breaks={"core": ">=1"}, conflicts={"core": "*"}, recommends={"helper": "*"})
        self.jar("app", {"fabric.mod.json": app})
        report = self.check()
        self.assertEqual(len(report["blockers"]), 2)
        self.assertIn("missing required dependency missing", str(report["blockers"]))
        self.assertIn("incompatible with core", str(report["blockers"]))
        self.assertIn("discouraged", str(report["warnings"]))
        self.assertIn("helper", str(report["warnings"]))
        self.assertIn("constraint not checked", str(report["warnings"]))

    def test_reserved_parent_id_cannot_supply_nested_mods(self):
        child = archive({"fabric.mod.json": fabric("child", provides=["needed"])})
        self.jar("bad", {"fabric.mod.json": fabric("minecraft", jars=[{"file": "child.jar"}]), "child.jar": child})
        self.jar("app", {"fabric.mod.json": fabric("app", depends={"needed": "*"})})
        report = self.check()
        self.assertIn("duplicate or reserved mod ID", str(report["blockers"]))
        self.assertIn("missing required dependency needed", str(report["blockers"]))
        self.assertEqual([m["id"] for m in report["inactive_mods"]], ["child"])

    def test_alias_does_not_shadow_runtime_versions(self):
        self.jar("ambiguous", {"fabric.mod.json": fabric("ambiguous", provides=["minecraft", "fabricloader"],
                                                         depends={"minecraft": "1.0", "fabricloader": "1.0"})})
        report = self.check()
        self.assertEqual(len(report["blockers"]), 2)
        self.assertIn("minecraft version mismatch", str(report["blockers"]))
        self.assertIn("fabricloader version mismatch", str(report["blockers"]))

    def test_wrong_loader_duplicate_ids_and_client_side(self):
        self.jar("one", {"fabric.mod.json": fabric("shared")})
        self.jar("two", {"fabric.mod.json": fabric("shared")})
        client = self.jar("client", {"fabric.mod.json": fabric("ui", environment="client")})
        self.assertTrue(modcheck.is_client_only(client, "fabric"))
        self.assertFalse(modcheck.is_client_only(client, "forge"))
        problems = str(self.check()["blockers"])
        self.assertIn("client-only", problems)
        self.assertIn("duplicate", problems)
        self.assertIn("no compatible forge", str(self.check("forge", "47.2.0")["blockers"]))

    def test_quilt_metadata_conditional_and_version_groups(self):
        app = quilt("route", depends=["quilt_loader", {"id": "optional", "optional": True},
                                      {"id": "core", "versions": {"all": [">=1", "<2"]}},
                                      {"id": "maybe", "unless": "core"}],
                    breaks=[{"id": "core", "versions": ">=2"}])
        self.jar("route", {"quilt.mod.json": app})
        self.jar("core", {"quilt.mod.json": quilt("core", version="1.5.0")})
        report = self.check("quilt", "0.26.1")
        self.assertEqual(report["blockers"], [])
        self.assertIn("conditional", str(report["warnings"]))
        self.jar("core", {"quilt.mod.json": quilt("core", version="2.1.0")})
        self.assertEqual(len(self.check("quilt", "0.26.1")["blockers"]), 2)
        client = self.jar("client", {"quilt.mod.json": {**quilt("ui"), "minecraft": {"environment": "client"}}})
        self.assertTrue(modcheck.is_client_only(client, "quilt"))

    def test_forge_multiple_mods_jar_version_and_sides(self):
        toml = '''
            modLoader="javafml"
            loaderVersion="[47,48)"
            [[mods]]
            modId="library"
            version="${file.jarVersion}"
            [[mods]]
            modId="server"
            [[dependencies.server]]
            modId="library"
            versionRange="[1.0,2.0)"
            mandatory=true
            side="SERVER"
            [[dependencies.server]]
            modId="viewer"
            mandatory=true
            side="CLIENT"
            [[dependencies.server]]
            modId="extras"
            mandatory=false
            [[dependencies.server]]
            modId="minecraft"
            versionRange="[1.20.1]"
            mandatory=true
        '''
        path = self.jar("forge", {"META-INF/mods.toml": toml, "META-INF/MANIFEST.MF":
                                   "Manifest-Version: 1.0\r\nImplementation-Version: 1.2.3\r\n"})
        self.assertFalse(modcheck.is_client_only(path, "forge"))
        report = self.check("forge", "47.2.1")
        self.assertEqual(report["mods"][0]["version"], "1.2.3")
        self.assertEqual(report["blockers"] + report["warnings"], [])
        self.assertIn("javafml", str(self.check("forge", "46.0.0")["blockers"]))
        self.assertIn("minecraft", str(self.check("forge", "47.2.1", game="1.20.2")["blockers"]))

    def test_neoforge_dependencies_and_jarjar(self):
        app = '''
            [[mods]]
            modId="app"
            [[dependencies.app]]
            modId="neoforge"
            versionRange="[21.1,)"
            [[dependencies.app]]
            modId="library"
            type="optional"
            versionRange="[2,)"
            [[dependencies.app]]
            modId="library"
            type="incompatible"
            versionRange="[1]"
            [[dependencies.app]]
            modId="library"
            type="discouraged"
        '''
        lib = '[[mods]]\nmodId="library"\nversion="1"'
        metadata = "META-INF/neoforge.mods.toml"
        inner = "META-INF/jarjar/library.jar"
        self.jar("test", {metadata: app, inner: archive({metadata: lib}),
                          "META-INF/jarjar/metadata.json": {"jars": [{"path": inner}]}})
        report = self.check("neoforge", "21.1.1", game="1.21.1")
        self.assertEqual(len(report["blockers"]), 2)
        self.assertIn("incompatible", str(report["blockers"]))
        self.assertIn("version mismatch", str(report["blockers"]))
        self.assertIn("discouraged", str(report["warnings"]))
        self.assertIn("neoforge version mismatch", str(self.check("neoforge", "21.0.1", game="1.21")["blockers"]))

    def test_neoforge_mod_id_and_language_version_are_distinct(self):
        toml = '''
            modLoader="javafml"
            loaderVersion="[2,)"
            [[mods]]
            modId="examplemod"
            [features.examplemod]
            javaVersion="[17,)"
            [[dependencies.examplemod]]
            modId="forge"
            versionRange="[47,)"
        '''
        self.jar("example", {"META-INF/mods.toml": toml})
        report = self.check("neoforge", "47.1.76")
        self.assertFalse(report["blockers"])
        self.assertIn("language loader", str(report["warnings"]))
        self.assertIn("java version mismatch", str(self.check("neoforge", "47.1.76", java=11)["blockers"]))
        self.assertIn("missing required dependency forge",
                      str(self.check("neoforge", "20.2.0", game="1.20.2")["blockers"]))

    def test_only_explicit_load_order_cycles_block(self):
        for name, other in (("first", "second"), ("second", "first")):
            self.jar(name, {"META-INF/mods.toml": f'''
                [[mods]]
                modId="{name}"
                [[dependencies.{name}]]
                modId="{other}"
                mandatory=true
                ordering="AFTER"
            '''})
        self.assertIn("ordering cycle", str(self.check("forge", "47.2.1")["blockers"]))

    def test_malformed_oversized_and_unsafe_inputs(self):
        for value in (b'{"do-not-print":0,"do-not-print":0}', fabric("do-not-print", jars=[{"file": "../lib.jar"}]),
                      b" " * (modcheck.MAX_METADATA + 1), {"schemaVersion": 1, "id": []}):
            with self.subTest():
                self.jar("invalid", {"fabric.mod.json": value})
                report = self.check()
                self.assertTrue(report["blockers"])
                self.assertNotIn("do-not-print", str(report))
        with patch.object(modcheck, "MAX_JARS", 0), self.assertRaises(ValueError):
            self.check()
        (self.folder / "invalid.jar").write_bytes(b"do-not-print")
        self.assertTrue(self.check()["blockers"])
        with self.assertRaises(ValueError):
            modcheck.is_client_only(self.folder / "invalid.jar", "fabric")
