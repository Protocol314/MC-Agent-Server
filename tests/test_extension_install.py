"""Operator-only paths exercised with local, inert bytes. No real JAR, Java or game process."""
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from mcagent import installer, opsmatrix, packfetch, packloader, packruntime
from mcagent.__main__ import main
from mcagent.extensions import artifacts, config, fabricmods, install, plugins, recipes, storage
from tools import check_extensions
from tools.check_plan import ROOT


def _template(values):
    groups = {}
    for field in values:
        group, _, child = field.rpartition(".")
        groups.setdefault(group, []).append(child)
    return "".join((group+":\n" if group else "") +
                   "".join(("  " if group else "")+key+": false\n" for key in keys)
                   for group, keys in groups.items())


def _resources(archive, edits, nested=()):
    if nested:
        child = io.BytesIO()
        with zipfile.ZipFile(child, "w") as bundle:
            _resources(bundle, edits, nested[1:])
        archive.writestr(nested[0], child.getvalue())
    else:
        for entry in edits:
            archive.writestr(entry["resource"], _template(entry["values"]))


class FixtureCase(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="ax"))).resolve()
        self.out = self.base / "new"
        self.platform = "x64_windows" if os.name == "nt" else "x64_linux"
        self.enterContext(patch.object(installer, "_platform", return_value=self.platform))
        for action in ("socket.create_connection", "subprocess.Popen", "mcagent.installer._download",
                       "mcagent.packloader._fetch", "mcagent.packboot.run_probe"):
            self.enterContext(patch(action, side_effect=AssertionError))
        self.enterContext(patch.object(storage, "regions", return_value=[]))
        self.java = self.enterContext(patch.object(installer, "portable_java", side_effect=self.private_java))
        self.loader = self.enterContext(patch.object(packloader, "install_loader", side_effect=self.fabric_loader))
        self.paper = self.enterContext(patch.object(artifacts, "HTTPSConnection"))
        self.responses = {}
        self.read = self.enterContext(patch.object(packfetch, "_response",
                                      side_effect=lambda url, provider: io.BytesIO(self.responses[url])))
        self.enterContext(patch.object(install.shutil, "disk_usage", return_value=type("Disk", (), {"free":64 << 30})))

    def private_java(self, assets, major):
        version = installer.TEMURIN[major]
        path = (assets / f"temurin-{version}-{self.platform}" / "jre" / "bin"
                / ("java.exe" if os.name == "nt" else "java"))
        path.parent.mkdir(parents=True)
        path.write_bytes(b"inert Java fixture")
        return {"java": str(path), "java_version": version, "java_sha256": installer._sha256(path),
                "jre_sha256": installer.JRE_SHA256[major][self.platform]}

    @staticmethod
    def fabric_loader(stage, java, target):
        plan = packloader.loader_plan(target)
        (stage / plan["launch_args"][1]).write_bytes(b"loader fixture")
        (stage / "server.jar").write_bytes(b"server fixture")
        (stage / "libraries").mkdir()
        (stage / "libraries" / "fabric").write_bytes(b"library fixture")
        return plan

    def synthetic(self, name, version="26.3", profile="original", wrong_id=None):
        components = recipes.components(name, version, profile)
        replies = []
        for server in components["servers"]:
            pin = recipes.LOCK["velocity"] if server["name"]=="velocity" else recipes.LOCK["paper"][version]
            data = server["name"].encode()
            self.enterContext(patch.dict(pin, size=len(data), sha256=hashlib.sha256(data).hexdigest()))
            response = io.BytesIO(data)
            response.status = 200
            replies.append(response)
        self.paper.return_value.getresponse.side_effect = replies
        projects = {p["project"]: p for p in components["projects"]}
        spec = recipes.source(self.example(name), version)[0]
        edits = (fabricmods.settings(spec, projects)[1] if components["backend"] == "fabric"
                 else plugins.overrides(spec, projects))
        for key, item in projects.items():
            row = next(p for p in recipes.PROJECTS[key]["artifacts"] if p["id"] == item["id"])
            archive = io.BytesIO()
            with zipfile.ZipFile(archive, "w") as z:
                if "plugin" in item:
                    z.writestr("plugin.yml", f"name: '{item['plugin']}'\r\nmain: app.Plugin\r\n")
                    z.writestr("app/Plugin.class", b"\xca\xfe\xba\xbe\0\0\0" + bytes([item["entry_java"]+44]))
                else:
                    mod_id = "wrong" if key == wrong_id else item.get("mod_id", key)
                    meta = {"schemaVersion": 1, "id": mod_id, "version": "1.0", "depends": {"minecraft": version}}
                    if key == "techreborn" and profile == "fabric":
                        inner = io.BytesIO()
                        with zipfile.ZipFile(inner, "w") as core:
                            core.writestr("fabric.mod.json", json.dumps({**meta, "id":"reborncore"}))
                        z.writestr("lib/core.jar", inner.getvalue())
                        meta["jars"] = [{"file":"lib/core.jar"}]
                    for i, (provider, number) in enumerate(item.get("required_embedded", {}).items()):
                        inner = io.BytesIO()
                        with zipfile.ZipFile(inner, "w") as child:
                            child.writestr("fabric.mod.json", json.dumps({**meta, "id": provider,
                                           "version": number, "jars": []}))
                        path = f"lib/approved{i}.jar"
                        z.writestr(path, inner.getvalue())
                        meta.setdefault("jars", []).append({"file": path})
                    if key == "grimac-fabric":
                        inner = io.BytesIO()
                        with zipfile.ZipFile(inner, "w") as child:
                            child.writestr("fabric.mod.json", json.dumps({"schemaVersion": 1, "id": "legacy",
                                           "version": "1.0", "depends": {"minecraft": "<26"}}))
                        z.writestr("lib/legacy.jar", inner.getvalue())
                        meta["jars"].append({"file": "lib/legacy.jar"})
                    z.writestr("fabric.mod.json", json.dumps(meta))
                changes = [entry for entry in edits.values() if entry["project"] == key]
                if changes:
                    _resources(z, changes, changes[0].get("nested", ()))
            raw = self.responses[item["url"]] = archive.getvalue()
            self.enterContext(patch.dict(row, size=len(raw), hashes={
                k:hashlib.new(k, raw).hexdigest() for k in ("sha1", "sha512")}))

    @staticmethod
    def example(name):
        return ROOT / "examples" / (name + ".json")

    def cli(self, *args, status=0):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = main(list(map(str, args)))
        self.assertEqual(code, status, err.getvalue())
        if out.getvalue():
            return json.loads(out.getvalue())

    def publish(self, name, version="26.3", profile="original"):
        self.synthetic(name, version, profile)
        command = ("extension-install", self.example(name), self.out, "--version", version)
        if profile != "original":
            command += ("--profile", profile)
        before = self.cli(*command, "--dry-run")
        self.assertEqual(list(self.base.iterdir()), [])
        self.assertFalse(before["installed"])
        self.read.assert_not_called()
        self.java.assert_not_called()
        self.paper.assert_not_called()
        result = self.cli(*command, "--approve", before["extension_sha256"])
        self.assertTrue(result["installed"] and result["files_verified"])
        self.assertFalse(any(result[k] for k in ("dry_run", "server_started", "runtime_verified",
                                                  "admission", "eula_accepted", "backup_scheduled")))
        self.assertEqual(list(self.base.iterdir()), [self.out])
        self.assertFalse(list(self.out.rglob("eula.txt")))
        self.assertFalse(list(self.out.rglob("*.mca")))
        check = self.cli("extension-check", self.out, "--expect", result["installation_sha256"])
        self.assertTrue(check["files_verified"])
        review = json.loads((self.out / "design.review.json").read_text(encoding="ascii"))
        runtime = json.loads((self.out / "runtime.json").read_text(encoding="ascii"))
        self.assertEqual(opsmatrix.matrix(review, runtime)["design_sha256"], before["design_sha256"])
        self.assertEqual(runtime, result["runtime"])
        return result


class Fixtures(FixtureCase):
    def test_custom_source_is_preserved_and_authority_is_not_imported(self):
        config_file = self.base / "edited.json"
        data = json.loads(self.example("trade_route").read_text(encoding="utf-8"))
        data.update(seed=12345678, backup_hours=4, minecraft_version="1.20.1")
        data["build_areas"][0]["origin"] = [400, 200]
        config_file.write_text(json.dumps(data), encoding="utf-8")
        plan = install.install(config_file, self.out)
        digest = plan["extension_sha256"]
        self.assertTrue(digest)
        data["seed"] += 1
        config_file.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError):
            install.install(config_file, self.out, approve=digest)
        source = ROOT / "examples/designs/build_hub.review.json"
        original = json.loads(source.read_text(encoding="utf-8"))
        for injection in ({"approve":digest}, {"review_only":False}, {"runtime":{}},
                          {"parameters":{**original["parameters"],"port":25568}}):
            config_file.write_text(json.dumps({**original, **injection}), encoding="utf-8")
            with self.assertRaises(ValueError):
                install.install(config_file, self.out)
        self.assertFalse(self.out.exists())
        self.paper.assert_not_called()
        self.java.assert_not_called()

    def test_publication_refuses_a_late_destination(self):
        def build(stage):
            storage.record(stage, "map.json", {"test":True})
            digest = storage.seal(stage, {"extension_sha256":"1"*64,"scenario":"test","minecraft_version":"26.3"}, {})
            self.out.mkdir()
            (self.out / "other").write_bytes(b"keep")
            return {"installation_sha256": digest}
        with self.assertRaises(ValueError):
            storage.publish(self.out, build)
        self.assertEqual((self.out / "other").read_bytes(), b"keep")
        self.assertEqual(list(self.base.iterdir()), [self.out])

    def test_approval_is_scoped_and_never_falls_back(self):
        path = self.example("guardian_raid")
        blocked = self.cli("extension-install", path, self.out, "--dry-run", status=2)
        self.assertEqual(blocked["minecraft_version"], "26.4.1")
        self.assertIn("26.3", blocked["available_versions"]["stable"])
        self.assertIsNone(blocked["extension_sha256"])
        report = install.install(path, self.out, version="26.3")
        fingerprint = report["extension_sha256"]
        self.assertEqual(fingerprint, install.install(path, self.out, version="26.3")["extension_sha256"])
        variants = ((path,self.base / "alt","26.3",25565), (path,self.out,"1.20.1",25565),
                    (path,self.out,"26.3",25566), (self.example("capture"),self.out,"26.3",25565))
        for source, dest, version, port in variants:
            with self.assertRaises(ValueError):
                install.install(source, dest, version=version, port=port, approve=fingerprint)
        with self.assertRaises(ValueError):
            install.install(path, self.out, approve=fingerprint)
        with patch.object(install.shutil, "disk_usage", return_value=type("Disk", (), {"free": 0})):
            self.assertIsNone(install.install(path, self.out, version="26.3")["extension_sha256"])
        self.assertEqual(list(self.base.iterdir()), [])
        self.java.assert_not_called()
        self.paper.assert_not_called()

    def test_preview_requires_opt_in_and_supported_revisions(self):
        source = self.example("market_district")
        report = install.install(source, self.out)
        self.assertTrue(report["preview"] and report["blockers"])
        self.assertIsNone(report["extension_sha256"])
        explicit = install.install(source, self.out, allow_preview=True)
        self.assertFalse(explicit["blockers"])
        self.assertEqual(explicit["servers"][0]["channel"], "BETA")
        with self.assertRaises(ValueError):
            install.install(source, self.out, approve=explicit["extension_sha256"])
        for item in (ROOT / "foo", self.base, Path.home() / ".mcagent"):
            with self.assertRaises((ValueError, FileNotFoundError)):
                install.install(source, item)
        for preset in ("city", "survival", "farmstead"):
            with self.assertRaises(ValueError):
                install.install(self.example(preset), self.out)
        spec = json.loads(source.read_text(encoding="utf-8"))
        user = self.base / "custom.json"
        for bad in ({**spec, "plugin_url":"https://invalid.example"},
                    {**spec, "options": {**spec["options"], "shops": True}}):
            user.write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaises(ValueError):
                install.install(user, self.out)
        spec["options"]["shops"] = 7
        spec["seed"] = -9223372036854775808
        user.write_text(json.dumps(spec), encoding="utf-8")
        result = install.install(user, self.out, version="26.3")
        self.assertEqual(result["plugin_settings"]["plugins/QuickShop-Hikari/config.yml"]["values"]["limits.default"], 7)
        self.assertNotEqual(result["city_sha256"], install.install(source, self.out, version="26.3")["city_sha256"])

    def test_proxy_publishes_independent_backends_and_redacts_material(self):
        result = self.publish("build_hub", "1.20.1")
        self.assertCountEqual([c.args[1] for c in self.java.call_args_list], [21,25])
        key = (self.out / "proxy" / "forwarding.secret").read_bytes()
        self.assertEqual(len(key), 64)
        self.assertNotIn(key, json.dumps(result).encode())
        self.assertNotIn(key, (self.out / storage.RECEIPT).read_bytes())
        for node, port in result["routes"]["servers"].items():
            root = self.out / node
            self.assertIn(key, (root / "config" / "paper-global.yml").read_bytes())
            self.assertIn(f"server-port={port}", (root/"server.properties").read_text())
            self.assertEqual((root/"paper.jar").read_bytes(), b"paper")
            self.assertEqual((root/"paper.jar").stat().st_nlink, 1)
        self.assertEqual(result["runtime"]["distribution"], "velocity")
        self.assertEqual(result["runtime"]["java_version"], installer.TEMURIN[25])
        (self.out / "proxy" / "forwarding.secret").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            storage.verify(self.out, result["installation_sha256"])

    def test_paper_publication_and_whole_tree_verification(self):
        result = self.publish("market_district")
        server = self.out / "server"
        script = server / ("start.cmd" if os.name=="nt" else "start.sh")
        self.assertIn("-jar paper.jar nogui", script.read_text())
        self.assertNotIn(str(self.base), script.read_text())
        self.assertEqual(len(list((server / "plugins").glob("*.jar"))), 3)
        self.assertIn("default: 3", (server / "plugins/QuickShop-Hikari/config.yml").read_text())
        self.assertIn("starting-balance: 100", (server / "plugins/Essentials/config.yml").read_text())
        with self.assertRaises(ValueError):
            storage.verify(self.out, "0"*64)
        with self.assertRaises(ValueError):
            install.install(self.example("market_district"), self.out, version="26.3")
        (server / "plugins" / "unexpected.jar").write_bytes(b"unexpected")
        with self.assertRaises(ValueError):
            storage.verify(self.out, result["installation_sha256"])

    def test_fabric_private_pack_and_matching_client(self):
        result = self.publish("guardian_raid")
        probe = packruntime.verify_pack(self.out / "pack")
        self.assertFalse(probe["runtime_verified"])
        self.assertEqual(probe["installation_sha256"], result["runtime"]["content_sha256"])
        with zipfile.ZipFile(self.out / "client.mrpack") as bundle:
            self.assertEqual(bundle.namelist(), ["modrinth.index.json"])
            data = json.loads(bundle.read("modrinth.index.json"))
        self.assertEqual(data["dependencies"], {"minecraft":"26.3", "fabric-loader":recipes.LOCK["fabric_loader"]})
        for item in data["files"]:
            original = self.out / "pack" / item["path"]
            copy = self.out / "server" / item["path"]
            self.assertEqual(original.read_bytes(), copy.read_bytes())
            self.assertFalse(copy.samefile(original))
            self.assertEqual(hashlib.sha512(copy.read_bytes()).hexdigest(), item["hashes"]["sha512"])
        self.assertIn("adventurez:blackstone_golem",
                      next((self.out / "server").rglob("spawn/0.mcfunction")).read_text(encoding="utf-8"))
        self.loader.assert_called_once()

    def test_no_partial_publication_for_failed_or_tampered_downloads(self):
        path = self.example("trade_route")
        self.synthetic("trade_route")
        report = install.install(path, self.out, version="26.3")
        self.responses[report["projects"][0]["url"]] = b"wrong bytes"
        with self.assertRaisesRegex(ValueError, "truncated"):
            install.install(path, self.out, version="26.3", approve=report["extension_sha256"])
        self.assertEqual(list(self.base.iterdir()), [])

    def test_paper_rejects_redirects_and_mismatched_bytes(self):
        item = recipes.components("build_hub","26.3")["servers"][0]
        for status in (302, 200):
            response = io.BytesIO(b"wrong bytes")
            response.status = status
            self.paper.return_value.getresponse.return_value = response
            with self.assertRaises(ValueError):
                artifacts.paper_download(item, self.base / str(status))
        with self.assertRaises(ValueError):
            artifacts.paper_download({**item, "url":"https://invalid.example"}, self.base/"other")
        self.assertEqual(self.paper.call_count, 2)
        for java in ("../../bin/java", "app & other/bin/java", "app%USER%/bin/java.exe", "a/../bin/java.exe"):
            with self.assertRaises(ValueError):
                config.launcher(java, "paper", config.launchers("paper"))

    def test_launcher_review_and_corrupt_fabric_copy(self):
        path = self.example("guardian_raid")
        self.synthetic("guardian_raid")
        first = install.install(path, self.out, version="26.3")
        with patch.object(config, "launch_template", return_value=("start.sh", b"changed")):
            with self.assertRaisesRegex(ValueError, "resolve blockers"):
                install.install(path, self.out, version="26.3", approve=first["extension_sha256"])
        self.loader.assert_not_called()
        with patch.object(artifacts.shutil, "copyfile", side_effect=lambda src, dst, **kw: dst.write_bytes(b"bad")):
            with self.assertRaisesRegex(ValueError, "Fabric copy"):
                install.install(path, self.out, version="26.3", approve=first["extension_sha256"])
        self.assertFalse(self.out.exists())

    def test_fabric_missing_dependency_and_plugin_identity_fail_closed(self):
        self.synthetic("growth_quarry")
        report = install.install(self.example("growth_quarry"), self.out, version="26.3")
        with self.assertRaisesRegex(ValueError, "RebornCore"):
            install.install(self.example("growth_quarry"), self.out, version="26.3",
                            approve=report["extension_sha256"])
        self.assertEqual(list(self.base.iterdir()), [])
        item = recipes.components("market_district", "26.3")["projects"][0]
        with self.assertRaises(ValueError):
            artifacts.inspect_plugin(io.BytesIO(b"not a plugin"),item,25,{})
        for owner, major in (("Other",item["entry_java"]), (item["plugin"], 26)):
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as jar:
                jar.writestr("plugin.yml", f"name: {owner}\nmain: Entry\n")
                jar.writestr("Entry.class", b"\xca\xfe\xba\xbe\0\0\0"+bytes([major+44]))
            with self.assertRaises(ValueError):
                artifacts.inspect_plugin(data,item,25,{})


class ReleaseInstallTests(FixtureCase):
    def test_review_cannot_authorize_another_profile_or_override_a_preview(self):
        path = self.example("market_district")
        trial = install.install(path, self.out, allow_preview=True)
        plain = install.install(path, self.out)
        self.assertEqual(plain["alternative"]["option"], "--profile fabric")
        selected = install.install(path, self.out, profile="fabric")
        self.assertNotEqual(selected["extension_sha256"], trial["extension_sha256"])
        self.assertEqual(selected["backend"], "fabric")
        self.assertFalse(selected["allow_preview"] or selected["preview"] or selected["blockers"])
        self.assertIsNone(selected["client_sha256"])
        for arguments in ({"profile":"fabric", "allow_preview":True}, {"profile":"fabric","version":"26.3"},
                          {"profile":"other"}, {"profile":"fabric","approve":trial["extension_sha256"]},
                          {"allow_preview":True, "approve":selected["extension_sha256"]},
                          {"profile":"fabric","version":"26.4","approve":selected["extension_sha256"]}):
            with self.assertRaises(ValueError):
                install.install(path, self.out, **arguments)
        self.read.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_in_memory_inspection_verifies_downloads_and_fabric_identity(self):
        name, game = "guardian_raid", "26.4.1"
        self.synthetic(name, game, "fabric")
        with patch.object(recipes, "RECIPES", {name:recipes.RECIPES[name]}), patch.object(
                recipes, "FABRIC_GAMES", (game,)):
            with redirect_stdout(io.StringIO()) as output:
                check_extensions.inspect_fabric()
            self.assertIn("2 files, 1 profiles", output.getvalue())
            pin = recipes.components(name, game, "fabric")["projects"][-1]
            data = self.responses[pin["url"]]
            self.responses[pin["url"]] = bytes(len(data))
            with self.assertRaisesRegex(ValueError, "changed Fabric release"):
                check_extensions.inspect_fabric()
        self.java.assert_not_called()
        self.loader.assert_not_called()
        self.assertEqual(list(self.base.iterdir()), [])

    def test_movement_profile_binds_permissions_and_reports_inactive_modules(self):
        result = self.publish("parkour_chain", "26.4.1", "fabric")
        self.assertEqual(result["mod_warnings"], [])
        self.assertEqual([m["id"] for m in result["inactive_mods"]], ["legacy"])
        self.assertFalse(result["client_pack"])
        self.assertIn("PacketEvents", " ".join(result["review_notes"]))
        config_path = self.out / "server/config/luckperms/luckperms.conf"
        self.assertEqual(json.loads(config_path.read_bytes())["storage-method"], "h2")
        config_path.write_bytes(b"{}")
        with self.assertRaises(ValueError):
            storage.verify(self.out, result["installation_sha256"])

    def test_approval_binds_reviewed_embedded_providers_before_download(self):
        path = self.example("closing_ring")
        kwargs = {"version": "26.4", "profile": "fabric"}
        review = install.install(path, self.out, **kwargs)
        pin = recipes.PROJECTS["grimac-fabric"]["artifacts"][0]["required_embedded"]
        self.assertTrue(review["extension_sha256"])
        with patch.dict(pin, cloud="changed"):
            changed = install.install(path, self.out, **kwargs)
            self.assertNotEqual(changed["extension_sha256"], review["extension_sha256"])
            with self.assertRaisesRegex(ValueError, "before approval"):
                install.install(path, self.out, approve=review["extension_sha256"], **kwargs)
        self.read.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_wrong_fabric_identity_blocks_publication(self):
        path = self.example("guardian_raid")
        self.synthetic("guardian_raid", "26.4.1", "fabric", wrong_id="icy-foes")
        review = install.install(path, self.out, profile="fabric")
        with self.assertRaisesRegex(ValueError, "mod ID"):
            install.install(path, self.out, profile="fabric", approve=review["extension_sha256"])
        self.assertEqual(list(self.base.iterdir()), [])

    def test_forwarding_and_immutable_pack_do_not_share_a_secret(self):
        result = self.publish("build_hub", "26.4", "fabric")
        key = (self.out / "proxy/forwarding.secret").read_bytes()
        self.assertEqual(len(key), 64)
        self.assertNotIn(key, json.dumps(result).encode())
        self.assertNotIn(key, (self.out / storage.RECEIPT).read_bytes())
        self.assertNotIn(key, (self.out / "server.mrpack").read_bytes())
        self.assertNotIn(key, (self.out / "pack/mcagent-pack.json").read_bytes())
        self.assertFalse((self.out / "client.mrpack").exists())
        self.assertEqual(packruntime.verify_pack(self.out / "pack")["installation_sha256"],
                         result["runtime"]["backend"]["content_sha256"])
        self.loader.assert_called_once()
        self.java.assert_called_once()
        for node in result["routes"]["servers"]:
            root = self.out / node
            self.assertIn(key, (root / "config/FabricProxy-Lite.toml").read_bytes())
            self.assertIn("online-mode=true", (root / "server.properties").read_text())
            self.assertFalse((root / "paper.jar").exists())
            self.assertFalse((root / "server.jar").samefile(self.out / "pack/server.jar"))
            launcher = (root / ("start.cmd" if os.name == "nt" else "start.sh")).read_text()
            self.assertIn("FABRIC_PROXY_SECRET_FILE", launcher)
            self.assertIn("fabric-server-launch.jar", launcher)
            self.assertNotIn(key, launcher.encode())
        (root / "config/FabricProxy-Lite.toml").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            storage.verify(self.out, result["installation_sha256"])


class ReleaseMatrixTests(unittest.TestCase):
    def test_all_release_profiles_with_synthetic_artifacts(self):
        for game in recipes.FABRIC_GAMES:
            for name in recipes.RECIPES:
                with self.subTest(game=game, scenario=name):
                    fixture = FixtureCase()
                    try:
                        fixture.setUp()
                        result = fixture.publish(name, game, "fabric")
                        self.assertEqual(result["runtime"]["profile"], "fabric")
                        self.assertEqual(result["minecraft_version"], game)
                        self.assertFalse(result["preview"] or result["allow_preview"])
                        self.assertFalse(result["mod_warnings"])
                        movement = name in ("drop_course", "parkour_chain", "closing_ring")
                        self.assertEqual(bool(result["inactive_mods"]), movement)
                        self.assertEqual((fixture.out / "server/config/luckperms/luckperms.conf").exists(), movement)
                        pack = "client.mrpack" if result["client_pack"] else "server.mrpack"
                        self.assertEqual([p.name for p in fixture.out.glob("*.mrpack")], [pack])
                        with zipfile.ZipFile(fixture.out / pack) as bundle:
                            meta = json.loads(bundle.read("modrinth.index.json"))
                        self.assertEqual(meta["dependencies"]["minecraft"], game)
                        for item in meta["files"]:
                            self.assertEqual(item["env"]["client"], "required" if result["client_pack"] else "unsupported")
                            for node in result["routes"]["servers"]:
                                target = fixture.out / node / item["path"]
                                self.assertEqual(hashlib.sha512(target.read_bytes()).hexdigest(),
                                                 item["hashes"]["sha512"])
                        for path in result["plugin_settings"]:
                            self.assertTrue((fixture.out / "server" / path).is_file())
                    finally:
                        fixture.doCleanups()
