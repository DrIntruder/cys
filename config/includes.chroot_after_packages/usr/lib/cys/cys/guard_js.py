"""Install Guard for npm packages. npm runs a package's own scripts while it installs, so those matter most."""
import json
import re
import tarfile
from pathlib import Path

from .guard import BIG, HIGH, LOW, PLACES, Reason, similar

STAGES = ("preinstall", "install", "postinstall", "prepare")
WELL_KNOWN = """angular async axios babel-core bcrypt bluebird body-parser bootstrap chalk classnames colors commander cors
cross-env debug discord.js dotenv electron esbuild eslint ethers event-stream express fs-extra glob got inquirer jest
jquery jsonwebtoken lodash minimist mocha moment mongodb mongoose mysql next node-fetch nodemailer nodemon passport pg
postcss preact prettier prisma puppeteer react react-dom react-router redis request rimraf rollup rxjs sass semver sequelize
sharp socket.io svelte tailwindcss typescript underscore uuid vite vue webpack webpack-cli winston ws yargs zod""".split()
DOWNLOADS = re.compile(r"\b(curl|wget|fetch|https?\.(get|request)|axios|Invoke-WebRequest)\b|require\(['\"](node:)?https?['\"]\)|from ['\"](node:)?https?['\"]")
RUNS = re.compile(r"child_process|\bexecSync\b|\bspawn(Sync)?\(")
UNSCRAMBLES = re.compile(r"(eval|Function)\s*\(\s*(atob|Buffer\.from|unescape)\s*\(|eval\(\s*[\w$.]+\(.{0,80}(base64|hex)", re.S)
SCRAMBLED = re.compile(r"_0x[0-9a-f]{4,}")
ALL_SETTINGS = re.compile(r"JSON\.stringify\(\s*process\.env\s*[,)]")
COMMENTS = re.compile(r"/\*.*?\*/|^\s*//[^\n]*", re.S | re.M)
NOT_CODE = 300_000  # larger than any honest install script written by hand, so a whole bundled program


def look_at(source, where):
    """Reasons to be careful with a script that npm runs while it installs."""
    found, source = [], COMMENTS.sub("", source)
    if UNSCRAMBLES.search(source):
        found.append(Reason(HIGH, "It unscrambles hidden code and runs it while it installs", where))
    elif len(SCRAMBLED.findall(source)) > 20:
        found.append(Reason(HIGH, "The code that runs during installation is scrambled so people cannot read it", where))
    place = PLACES.search(source) if len(source) < NOT_CODE else None
    if place:
        found.append(Reason(HIGH, f"It mentions a place attackers look in or send to: {place.group()}", where))
    online = DOWNLOADS.search(source)
    if ALL_SETTINGS.search(source) and online and len(source) < NOT_CODE:
        found.append(Reason(HIGH, "It reads all your settings and goes online while it installs", where))
    elif online:
        # Common in honest packages that fetch a ready-built program.
        found.append(Reason(LOW, "It downloads something while it installs", where))
    if RUNS.search(source):
        found.append(Reason(LOW, "It starts other programs while it installs", where))
    return found


def look_at_command(command, where):
    """Reasons to be careful with the command itself, as written in package.json."""
    if re.search(r"(curl|wget)\b.*\|\s*(ba|da|z)?sh\b|\$\((curl|wget)|base64\s+(-d|--decode)", command):
        return [Reason(HIGH, "It downloads a program and runs it straight away while it installs", where)]
    return look_at(command, where)


def check(path, name):
    """Every reason to be careful with a downloaded npm package, most serious first."""
    found = []
    known = similar(name, WELL_KNOWN) if not name.startswith("@") else None
    if known:
        found.append(Reason(HIGH, f"Its name is almost the same as the well-known package {known}"))
    with tarfile.open(path) as archive:
        # Everything is in one folder, usually called package.
        inside = {item.name.split("/", 1)[-1]: item for item in archive if item.isfile()}
        if "package.json" not in inside:
            return found
        about = json.loads(archive.extractfile(inside["package.json"]).read())
        scripts = about.get("scripts") if isinstance(about.get("scripts"), dict) else {}
        waiting, seen = [], set()
        for stage in STAGES[:3]:
            command = scripts.get(stage)
            if isinstance(command, str):
                found += look_at_command(command, f"{stage} in package.json")
                waiting += re.findall(r"[\w@./-]+\.(?:c|m)?js\b", command)
                # "node install" means install.js
                waiting += [f"{word}.js" for word in re.findall(r"\bnode\s+([\w./-]+)(?=\s|$)", command) if not word.endswith("js")]
        while waiting and len(seen) < 30:
            file = str(Path(waiting.pop())).removeprefix("./")
            if file in seen or file not in inside or inside[file].size > BIG:
                continue
            seen.add(file)
            source = archive.extractfile(inside[file]).read().decode("utf-8", "replace")
            found += look_at(source, file)
            for other in re.findall(r"require\(['\"](\.[\w./-]+)['\"]\)", source):
                base = str((Path(file).parent / other)).removeprefix("./")
                waiting += [base if base.endswith("js") else f"{base}.js", f"{base}/index.js"]
    kept, said = [], set()
    for reason in found:
        if reason.text not in said:
            said.add(reason.text)
            kept.append(reason)
    return sorted(kept, key=lambda reason: reason.level != HIGH)
