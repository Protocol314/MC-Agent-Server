"""Classify local server logs without returning their raw, untrusted text."""
import os
import re
import stat
from pathlib import Path

from .job import require

MAX_LOG = 32 << 20
MAX_IDENTIFIERS = 24
_COLOR = re.compile(r"\x1b\[[0-9;]{0,32}m")
# Console and file layouts from Log4j, with an optional Forge logger name.
_READY = re.compile(
    r"(?:\[(?:[^\]\r\n]{1,16} )?[0-9]{2}:[0-9]{2}:[0-9]{2}(?:[.,][0-9]{1,6})?\] )?"
    r"\[Server thread/INFO\](?: \[(?:[A-Za-z0-9_./$-]{1,120}[./])?(?:DedicatedServer|MinecraftServer)/?\])?"
    r': Done \([0-9]{1,8}(?:[.,][0-9]{1,6})?s\)! For help, type "help"(?: or "\?")?')
_MOD = re.compile(r"""\b(?:from mod |for mod |Mod ID: ['"]?)([a-z][a-z0-9_-]{1,63})"""
                  r"""(?=\s|->|[,'")\]]|$)""")
_CONFIG = re.compile(r"""(?:^|[\s('"\[])((?:[a-zA-Z0-9_-]{1,48}\.)?mixins?(?:\.[a-zA-Z0-9_-]{1,48})?\.json)"""
                     r"""(?=[:\s,'"\])]|$)""")
_CHAT = re.compile(r"\]: (?:\[Not Secure\] )?(?:<[^>]{1,64}> |\[CHAT\] )")
_WARN = re.compile(r"^(?:\[[^\]]{1,32}\] )?\[(?:[^\]]{1,64}/)?warn\]")

# Use fixed descriptions. In particular, never copy launch arguments, stack
# traces, player messages, filesystem paths or exception messages to reports.
_FAILURES = (
    ("Minecraft or JVM crash reported",
     ("---- minecraft crash report ----", "this crash report has been saved",
      "a fatal error has been detected by the java runtime", "exception in server tick loop")),
    ("Java class version mismatch",
     ("unsupportedclassversionerror", "unsupported class file major version",
      "compiled by a more recent version of the java runtime")),
    ("JVM memory exhaustion", ("outofmemoryerror", "could not reserve enough space for object heap")),
    ("JVM or server launcher failed",
     ("could not create the java virtual machine", "could not find or load main class",
      "unable to access jarfile", "invalid or corrupt jarfile")),
    ("Server port binding failed", ("failed to bind to port", "address already in use", "java.net.bindexception")),
    ("Server EULA acceptance missing", ("you need to agree to the eula",)),
    ("Mod dependency or version conflict",
     ("incompatible mods found", "incompatible mod set", "some of your mods are incompatible",
      "mod resolution failed", "modresolutionexception", "found duplicate mods",
      "missing or unsupported mandatory dependencies", "missing mandatory dependencies",
      "missingmodsexception", "duplicate mods found", "duplicatemodsexception")),
    ("Mod initialization failed",
     ("modloadingexception", "modloadingfailureexception", "loadingfailedexception", "could not execute entrypoint",
      "failed to complete lifecycle event", "failed to load mods", "errors during mod loading")),
    ("Server startup or execution failed",
     ("failed to start the minecraft server", "failed to start the server", "failed to start minecraft server",
      "failed to initialize server", "encountered an unexpected exception", 'exception in thread "main"',
      'exception in thread "server thread"',
      "/fatal]", "[fatal]", "fatal exception")),
)
_FATAL_MIXIN = (
    "mixinapplyerror", "mixintransformererror", "mixininitialisationerror", "mixinprepareerror",
    "critical injection failure", "injection.throwables.injectionerror",
)
_MIXIN_FAILURE = (
    "invalidmixinexception", "invalidinjectionexception", "invalidaccessorexception",
    "failed injection check", "mixin apply failed", "mixin prepare failed",
    "mixintargetalreadyloadedexception", "error initialising mixin config",
)
_MIXIN_WARNING = ("overwrite conflict", "@redirect conflict", "already redirected by",
                  "injection warning", "mixin conflict", "mixin target", "force-disabling mixin")
_LINKAGE = ("noclassdeffounderror", "classnotfoundexception", "nosuchmethoderror",
            "nosuchfielderror", "abstractmethoderror", "incompatibleclasschangeerror", "illegalaccesserror")


def is_ready_line(line: str) -> bool:
    """A full dedicated server record is one signal. It cannot attest a process."""
    return "Done (" in line and _READY.fullmatch(_COLOR.sub("", line).strip().lstrip("\ufeff")) is not None


def _matches(text, fragments):
    return any(fragment in text for fragment in fragments)


def _classify(text, blockers, warnings):
    warn = _WARN.match(text)
    if _matches(text, ("invalid dist dedicated_server", "in environment type server", "cannot load client-only")):
        optional = warn and "error loading class:" in text
        (warnings if optional else blockers).add("Client-only class referenced on a dedicated server")
    for message, fragments in _FAILURES:
        if _matches(text, fragments):
            blockers.add(message)
    fatal_mixin = _matches(text, _FATAL_MIXIN)
    if (fatal_mixin or _matches(text, _MIXIN_FAILURE)
            or ("mixin" in text and "failed" in text
                and _matches(text, ("apply", "prepare", "transformation", "mixin config")))):
        (warnings if warn and not fatal_mixin else blockers).add("Mixin application or injection failed")
    elif (_matches(text, _MIXIN_WARNING)
          or ("reference map" in text and "could not be read" in text)
          or ("mixin config" in text and "minversion" in text)):
        warnings.add("Mixin conflict or configuration warning")
    if _matches(text, _LINKAGE):
        (warnings if warn or "error loading class:" in text else blockers).add("Missing or incompatible Java class")
    if "/error]" in text and not blockers:
        warnings.add("Server logged an error, review the private log")


def _collect(pattern, line, names):
    for match in pattern.finditer(line):
        if len(names) >= MAX_IDENTIFIERS:
            break
        names.add(match[1])


def analyze_log(path: Path) -> dict:
    """Inspect one plain text log or crash report. No file content is executable."""
    done = False
    blockers, warnings, mods, configs = set(), set(), set(), set()
    try:
        require(path.resolve(strict=True) == Path(os.path.abspath(path)), "linked server log")
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "expected an unlinked regular log")
        require(info.st_size <= MAX_LOG, "log exceeds 32 MiB")
        with path.open("rb") as stream:
            require(os.path.samestat(info, os.fstat(stream.fileno())), "server log changed while opening")
            remaining = MAX_LOG
            while raw := stream.readline(remaining + 1):
                remaining -= len(raw)
                require(remaining >= 0, "log exceeds 32 MiB")
                require(b"\0" not in raw and not raw.startswith(b"\x1f\x8b"), "expected a plain text log")
                line = _COLOR.sub("", raw.decode("utf-8", errors="replace")).strip()
                if not line or _CHAT.search(line):
                    continue
                done |= is_ready_line(line)
                text = line.lower()
                _classify(text, blockers, warnings)
                if "mixin" in text or "mod id:" in text or "from mod " in text:
                    _collect(_MOD, line, mods)
                    _collect(_CONFIG, line, configs)
    except (OSError, RuntimeError):
        raise ValueError("cannot read server log") from None
    return {"done": done, "blockers": sorted(blockers), "warnings": sorted(warnings),
            "mod_ids": sorted(mods), "mixin_configs": sorted(configs), "runtime_verified": False}
