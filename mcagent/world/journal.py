"""Write-ahead records for an isolated format-2 candidate under the operator lock."""
import re

from .. import backup, runtime
from ..job import digest, require
from tools.check_plan import load_plan
from . import writer

_HEX = re.compile("[a-f0-9]{64}")


def _valid_hashes(data):
    return isinstance(data, dict) and data.keys() <= {"region","entities","poi"} and all(
        isinstance(v,str) and _HEX.fullmatch(v) for v in data.values())


def _entry(item):
    return (isinstance(item,dict) and set(item)=={"before","after"} and _valid_hashes(item["before"])
            and _valid_hashes(item["after"]) and "region" in item["after"])


def _unchanged_or_written(actual, item):
    before, after = item["before"], item["after"]
    return all(actual.get(key) in (before.get(key), after.get(key))
               for key in set(actual) | set(before) | set(after))


class Journal:
    """A pending group may contain any mix of the exact original and proposed files."""
    def __init__(self, home, source, revision, regions):
        self.home = home
        self.path = home / "generation.json"
        self.hold = home / "generation.held.json"
        self.revision = revision
        require(not self.hold.exists(), "generation quarantined, reconcile the private candidate")
        self.keys = {f"{a},{b}" for a,b in regions}
        if not self.path.exists():
            self.candidate = backup.copy_release(home,source)
            self.data = {"format":2,"revision":revision,"candidate":self.candidate.name,
                         "pending":{},"completed":{}}
            self.save()
            return
        try:
            require(self.path.resolve()==self.path and self.path.stat().st_size <= 2**22,
                    "invalid generation file")
            data = load_plan(self.path)
            require(isinstance(data,dict) and data.pop("seal",None) == digest(data), "bad checkpoint seal")
            require(set(data)=={"format","revision","candidate","pending","completed"} and data["format"]==2,
                    "invalid checkpoint format")
            name = data["candidate"]
            require(isinstance(name,str) and re.fullmatch("[0-9a-f]{32}",name) and name!=source.name,
                    "invalid candidate")
            target = home/"releases"/name
            require(target.resolve()==target and target.is_dir(),"candidate missing")
            self.data,self.candidate=data,target
            require(isinstance(data["revision"],str) and _HEX.fullmatch(data["revision"])
                    and isinstance(data["pending"],dict) and isinstance(data["completed"],dict)
                    and len(data["pending"])<=1
                    and not data["pending"].keys() & data["completed"].keys()
                    and all(_entry(e) for group in (data["pending"],data["completed"]) for e in group.values()),
                    "invalid checkpoint contents")
        except (ValueError, OSError, TypeError, RecursionError):
            self.quarantine()
        # A changed request must leave a valid checkpoint available to the original review.
        require(data["revision"]==revision, "different generation in progress")
        if not (data["pending"].keys() | data["completed"].keys()) <= self.keys:
            self.quarantine()

    def save(self):
        runtime.store(self.path,{**self.data,"seal":digest(self.data)})

    def quarantine(self):
        runtime.store(self.hold,{"state":"held","revision":self.revision,
                                 "reason":"candidate or checkpoint integrity mismatch"})
        raise ValueError("generation quarantined, keep the baseline and reconcile the private candidate")

    def check(self, key, before, actual):
        done = self.data["completed"]
        if key in done:
            if done[key] != {"before":before,"after":actual}:
                self.quarantine()
            return True
        pending = self.data["pending"]
        if pending:
            if key not in pending or pending[key]["before"]!=before or not _unchanged_or_written(actual,pending[key]):
                self.quarantine()
            if actual==pending[key]["after"]:
                self.finish(key,actual)
                return True
        elif before!=actual:
            self.quarantine()
        return False

    def prepare(self, key, before, after):
        item={"before":before,"after":after}
        pending=self.data["pending"]
        if not _entry(item) or (pending and pending!={key:item}):
            self.quarantine()
        self.data["pending"]={key:item}
        self.save()

    def finish(self,key,result):
        item=self.data["pending"].get(key)
        if not item or item["after"]!=result:
            self.quarantine()
        self.data["completed"][key]=item
        self.data["pending"]={}
        self.save()

    def write(self, original, target, rx, rz, updates, *, scope, profile, before, check_room):
        key=f"{rx},{rz}"

        def stage(proposal, size):
            check_room(size)
            if writer.hashes(original,rx,rz)!=before:
                self.quarantine()
            if self.check(key,before,writer.hashes(target,rx,rz)):
                raise ValueError("candidate finished by another writer")
            self.prepare(key,before,proposal)

        result=writer.replace_region(original,target,rx,rz,updates,scope=scope,profile=profile,
                                     prepare=stage,temp_dir=self.home)
        self.finish(key,result)
        return result
