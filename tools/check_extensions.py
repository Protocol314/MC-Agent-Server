"""Verify the extension lock without installing or executing a provider artifact."""
import argparse
from collections import Counter
from http.client import HTTPSConnection
import json
from pathlib import Path
import sys
from urllib.parse import urlencode

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mcagent.extensions import recipes
from mcagent.job import require
from mcagent.versions import RELEASES


def get(host, route):
    """Serial checks, public endpoints only, no supplied credentials or redirects."""
    connection = HTTPSConnection(host, timeout=30)
    try:
        connection.request("GET", route, headers={"User-Agent": recipes.USER_AGENT, "Accept": "application/json"})
        with connection.getresponse() as response:
            require(response.status == 200, f"{host} returned HTTP {response.status}")
            raw = response.read((8 << 20) + 1)
            require(len(raw) <= 8 << 20, "excessive provider metadata")
            return json.loads(raw)
    finally:
        connection.close()


def providers():
    lock = recipes.LOCK
    builds = [("paper", pin) for pin in lock["paper"].values()] + [("velocity", lock["velocity"])]
    for name, pin in builds:
        item = recipes.server_artifact(name, pin)
        route = f"/v3/projects/{name}/versions/{pin['version']}/builds/{pin['build']}"
        data = get("fill.papermc.io", route)
        file = data["downloads"]["server:default"]
        require(data["id"] == pin["build"] and data["channel"] == pin["channel"]
                and file["url"] == item["url"] and file["name"] == item["filename"]
                and file["checksums"]["sha256"] == pin["sha256"] and file["size"] == pin["size"],
                "changed PaperMC build " + item["filename"])
    print(f"PaperMC - {len(builds)} builds", flush=True)
    rows = [(p, row) for p in recipes.PROJECTS.values() for row in p["artifacts"]]
    for i in range(0, len(rows), 40):
        group = rows[i:i+40]
        ids = [row["id"] for _,row in group]
        query = urlencode({"ids":json.dumps(ids, separators=(",", ":"))})
        versions = {v["id"]:v for v in get("api.modrinth.com", "/v2/versions?" + query)}
        for project, row in group:
            v = versions.get(row["id"])
            require(v and v["project_id"] == project["id"] and v["version_type"] == "release"
                    and v["version_number"] == row["version"] and project["platform"] in v["loaders"]
                    and set(row["games"]) <= set(v["game_versions"])
                    and set(row["requires"]) == {d["project_id"] for d in v["dependencies"]
                                                if d["dependency_type"] == "required"}
                    and any(f["primary"] and all(f[k] == row[k] for k in ("url", "filename", "size", "hashes"))
                            for f in v["files"]), "changed Modrinth release " + row["id"])
    print(f"Modrinth - {len(rows)} release files", flush=True)
    for game in RELEASES:
        entries = get("meta.fabricmc.net", "/v2/versions/loader/" + game)
        require(any(e["loader"]["version"] == lock["fabric_loader"] and e["loader"]["stable"]
                    for e in entries), "missing stable Fabric Loader for " + game)
    print(f"Fabric Loader - {len(RELEASES)} game versions")


def check(online):
    index = recipes.listing()["scenarios"]
    counts = Counter()
    for key, row in index.items():
        for version in RELEASES:
            state = "stable" if version in row["stable"] else "preview" if version in row["preview"] else "blocked"
            counts[state] += 1
        require(row["stable"], "no stable installation for " + key)
    require(all(k == p["version"] and k in RELEASES for k,p in recipes.LOCK["paper"].items()),
            "incorrect Paper version")
    for name, project in recipes.PROJECTS.items():
        for artifact in project["artifacts"]:
            for game in artifact["games"]:
                require(game in RELEASES and recipes._jar(name,game,project["platform"])["id"] == artifact["id"],
                        "inconsistent game pin")
    print(f"{len(index)} designs x {len(RELEASES)} releases - {dict(counts)}", flush=True)
    if online:
        providers()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", action="store_true", help="compare with public PaperMC, Modrinth and Fabric metadata")
    check(parser.parse_args().online)
