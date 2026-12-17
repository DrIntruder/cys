"""Install Guard: look inside Python packages before pip installs them.

Reads the code without running it and explains what is unusual. It asks, never
decides: plenty of honest packages do some of these things. Another scanner can
be added to SCANNERS. It takes a Path and returns a list of Reason.
"""
import ast
import re
import tarfile
import warnings
import zipfile
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

HIGH, LOW = "high", "low"
BIG = 2_000_000  # files larger than this are data, not code
# Often copied by fakes with a letter or two changed.
WELL_KNOWN = """aiohttp ansible anyio attrs awscli azure-core beautifulsoup4 black boto3 boto botocore cachetools celery certifi
cffi charset-normalizer click colorama cryptography cython django docker fastapi filelock flask fsspec gitpython grpcio
gunicorn httpx huggingface-hub idna ipython jinja2 jmespath joblib jsonschema jupyter keras kubernetes langchain lightgbm
lxml markdown markupsafe matplotlib mypy nltk numpy openai opencv-python openpyxl packaging pandas paramiko pillow pip
platformdirs playwright pluggy poetry protobuf psutil psycopg psycopg2 pyasn1 pycparser pydantic pygments pyjwt pymongo pymysql
pyopenssl pytest python-dateutil pytorch pytz pyyaml redis regex requests rich ruff s3fs scikit-learn scipy scrapy seaborn
selenium setuptools shap six sqlalchemy sqlparse starlette streamlit tensorflow termcolor toml tomli torch tornado tox
tqdm transformers typer typing-extensions urllib3 uvicorn virtualenv werkzeug wheel wrapt xgboost yarl zipp""".split()

NETWORK = {"socket", "urllib", "urllib.request", "http.client", "requests", "httpx", "aiohttp", "ftplib", "smtplib", "telnetlib"}
RUNS = re.compile(r"^(os\.(system|popen|exec\w*|spawn\w*|posix_spawn)|subprocess\.\w+|pty\.spawn)$")
HIDES = re.compile(r"^(base64\.\w*decode\w*|codecs\.decode|zlib\.decompress|marshal\.loads|bytes\.fromhex|lzma\.decompress|gzip\.decompress)$")
EXECUTES = {"exec", "eval", "builtins.exec", "builtins.eval"}
PLACES = re.compile(r"\.ssh\b|\.aws/cred|\.gnupg|\.git-credentials|\.npmrc|\.pypirc|\.netrc|Login Data|logins\.json|cookies\.sqlite"
                    r"|wallet\.dat|/etc/shadow|discord(app)?\.com/api/webhooks|api\.telegram\.org/bot|\.config/autostart|/etc/cron|authorized_keys")


@dataclass
class Reason:
    level: str
    text: str
    where: str = ""


def names(node, known):
    """The full dotted name a call uses, following "import x as y"."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Call):  # bytes.fromhex(...), __import__("os").system(...)
        inner = node.func.id if isinstance(node.func, ast.Name) else ""
        first = node.args[0].value if node.args and isinstance(node.args[0], ast.Constant) else None
        if inner == "__import__" and isinstance(first, str):
            return ".".join([first, *reversed(parts)])
        return ""
    if not isinstance(node, ast.Name):
        return ""
    return ".".join([known.get(node.id, node.id), *reversed(parts)])


def look_at(source, where, installs=False):
    """Reasons to be careful with one Python file. "installs" is for code pip runs by itself."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return [Reason(HIGH, "The code that runs during installation cannot be read", where)] if installs else []
    known, imports, found = {}, set(), []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for item in node.names:
                known[item.asname or item.name.split(".")[0]] = item.name if item.asname else item.name.split(".")[0]
                imports.add(item.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)
            for item in node.names:
                known[item.asname or item.name] = f"{node.module}.{item.name}"
    runs = hides = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            called = names(node.func, known)
            line = f"{where}, line {node.lineno}"
            runs = runs or bool(RUNS.match(called))
            hides = hides or bool(HIDES.match(called))
            if called in EXECUTES and any(isinstance(inner, ast.Call) and HIDES.match(names(inner.func, known))
                                          for argument in node.args for inner in ast.walk(argument)):
                found.append(Reason(HIGH, "It unscrambles hidden code and runs it", line))
        elif isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):
            text = node.value if isinstance(node.value, str) else node.value.decode("latin-1")
            place = PLACES.search(text) if len(text) < 2000 else None
            if place and not re.search(r"(^|/)(tests?|docs|examples)/", where):
                found.append(Reason(HIGH if installs else LOW, f"It mentions a place attackers look in or send to: {place.group()}",
                                    f"{where}, line {node.lineno}"))
    if installs:
        if imports & NETWORK or any(name.split(".")[0] in ("requests", "httpx", "aiohttp") for name in imports):
            found.append(Reason(HIGH, "It connects to the internet while it installs", where))
        if runs:
            found.append(Reason(LOW, "It starts other programs while it installs", where))
        if hides and not any(reason.text.startswith("It unscrambles") for reason in found):
            found.append(Reason(LOW, "It unscrambles data while it installs", where))
    return found


def files(path):
    """Python files in a package archive, as (name, text)."""
    if path.suffix in (".whl", ".zip"):
        with zipfile.ZipFile(path) as archive:
            for item in archive.infolist():
                if item.filename.endswith((".py", ".pth")) and item.file_size <= BIG:
                    yield item.filename, archive.read(item).decode("utf-8", "replace")
    else:
        with tarfile.open(path) as archive:
            for item in archive:
                if item.isfile() and item.name.endswith((".py", ".pth")) and item.size <= BIG:
                    yield item.name, archive.extractfile(item).read().decode("utf-8", "replace")


def basic_check(path):
    """The check that comes with Cys."""
    found = []
    for name, text in files(path):
        if name.endswith(".pth"):
            # Two old and harmless uses: setuptools itself, and packages that share one name.
            known = name == "distutils-precedence.pth" or text.startswith("import sys, types, os;has_mfs = sys.version_info")
            starts = name.count("/") == 0 or ".data/" in name
            if starts and not known and re.search(r"^import[ \t]", text, re.M):
                found.append(Reason(HIGH, "It runs code every time Python starts", name))
            continue
        # A source archive's setup.py is the one file pip runs before you have used anything.
        found += look_at(text, name, installs=path.suffix != ".whl" and name.count("/") <= 1 and name.endswith("setup.py"))
    seen, kept = set(), []
    for reason in found:
        if reason.text not in seen:
            seen.add(reason.text)
            kept.append(reason)
    return kept


SCANNERS = [basic_check]


def plain(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def looks_like(name):
    """The well-known Python package a name could be mistaken for, or None."""
    return similar(plain(name), WELL_KNOWN)


def similar(name, known_names):
    if name in known_names or len(name) < 4:
        return None
    for known in known_names:
        if len(known) < 4 or abs(len(known) - len(name)) > 1:
            continue
        swapped = sorted(known) == sorted(name) and sum(a != b for a, b in zip(known, name)) == 2
        if swapped or one_letter_apart(known, name):
            return known
    return None


def one_letter_apart(one, other):
    blocks = SequenceMatcher(None, one, other, autojunk=False).get_matching_blocks()
    return max(len(one), len(other)) - sum(block.size for block in blocks) == 1


def check(path, name):
    """Every reason to be careful with a downloaded package, most serious first."""
    found = []
    known = looks_like(name)
    if known:
        found.append(Reason(HIGH, f"Its name is almost the same as the well-known package {known}"))
    for scanner in SCANNERS:
        found += scanner(Path(path))
    return sorted(found, key=lambda reason: reason.level != HIGH)
