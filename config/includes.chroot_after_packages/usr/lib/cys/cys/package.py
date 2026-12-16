"""Test a whole Python package in the Virus Lab: install it, then use it, and see what it does."""
import json
import re
import tarfile
import zipfile
from pathlib import Path

TESTER = "/usr/libexec/cys-test-package"
WORK = Path.home() / "VirusLab/.package-test"  # cys-test-package uses the same folder
MARKS = re.compile(r"^(\./)?([^/]+/)?(setup\.py|pyproject\.toml|PKG-INFO)$")
# What installing any package starts: Python, pip and the tools that build C code.
TOOLS = re.compile(r"/(python[\d.]*|pip[\d.]*|uname|ldconfig(\.real)?|lsb_release|gcc[\w.-]*|cc|cc1|ld[\w.-]*|as|collect2|dirname|"
                   r"getopt|cut|tr|cys-test-package)$")


class Locked(Exception):
    """The archive needs a password first."""


def is_package(path):
    """Is this an archive that pip could install?"""
    name = Path(path).name.lower()
    if name.endswith((".whl", ".zip")):
        try:
            with zipfile.ZipFile(path) as archive:
                inside = archive.infolist()
        except zipfile.BadZipFile:
            return False
        if any(item.flag_bits & 1 for item in inside):
            raise Locked("This archive is locked with a password. Unpack it in Files first, then test the package inside. "
                         "Malware samples often use the password infected.")
        return name.endswith(".whl") or any(MARKS.match(item.filename) for item in inside)
    if name.endswith((".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")):
        try:
            with tarfile.open(path) as archive:
                return any(MARKS.match(item) for item in archive.getnames())
        except tarfile.TarError:
            return False
    return False


def own_doing(kind, value):
    if kind == "programs":
        return bool(TOOLS.search(value))
    return kind in ("changed", "deleted") and value.startswith(str(WORK))


def notes(work=WORK):
    """What to tell the person about how the test went."""
    try:
        result = json.loads((work / "result.json").read_text())
    except (OSError, ValueError):
        return ["The test did not get as far as using the package."]
    said = []
    if not result["installed"]:
        said.append("pip could not install it, so this shows only what it did while trying.")
    elif result["used"]:
        said.append("Cys installed it, then loaded it: " + ", ".join(result["used"]) + ".")
    if result["missing"]:
        said.append("It needs other packages that are not here, so part of it did not run: "
                    + ", ".join(result["missing"]) + ".")
    return said
