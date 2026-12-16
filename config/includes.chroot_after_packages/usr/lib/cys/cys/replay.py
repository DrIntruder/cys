"""Attack Replay: what a file did, step by step, with the names attackers' techniques have in MITRE ATT&CK."""
import html
import re
from datetime import datetime

# What each recorded action means. The first match wins. ATT&CK v20 names.
SECRETS = [
    (r"/\.ssh/(id_|.*_(rsa|dsa|ecdsa|ed25519))", "SSH keys", "T1552.004", "Private Keys"),
    (r"/\.gnupg/(private-keys|secring)", "encryption keys", "T1552.004", "Private Keys"),
    (r"/\.(aws|azure|config/gcloud|kube|docker)/|/\.(netrc|pypirc|npmrc|git-credentials)$", "account keys", "T1552.001", "Credentials In Files"),
    (r"(logins\.json|key4\.db|Login Data)$", "saved browser passwords", "T1555.003", "Credentials from Web Browsers"),
    (r"(cookies\.sqlite|/Cookies)$", "website sign-ins", "T1539", "Steal Web Session Cookie"),
    (r"\.kdbx$|/(\.0-)?accounts[^/]*\.csv$|/[^/]*(password|wallet)[^/]*\.(txt|csv|dat|json)$", "password files", "T1552.001", "Credentials In Files"),
    (r"^/etc/g?shadow-?$", "the system's password file", "T1003.008", "/etc/passwd and /etc/shadow"),
]
STARTUP = [
    (r"/autostart/", "T1547.013", "XDG Autostart Entries"),
    (r"/systemd/", "T1543.002", "Systemd Service"),
    (r"/(etc|var/spool)/cron", "T1053.003", "Cron"),
    (r"ld\.so\.preload", "T1574.006", "Dynamic Linker Hijacking"),
    (r"/(rc\.local|init\.d/)", "T1037.004", "RC Scripts"),
    (r"", "T1546.004", "Unix Shell Configuration Modification"),
]
PROGRAMS = [
    (r"/(curl|wget)$", "T1105", "Ingress Tool Transfer"),
    (r"/(sudo|pkexec|su)$", "T1548.003", "Sudo and Sudo Caching"),
    (r"/(ba|da|z)?sh$", "T1059.004", "Unix Shell"),
    (r"/python[\d.]*$", "T1059.006", "Python"),
]
ORDER = ["locked", "secrets", "startup", "contacts", "deleted", "changed", "programs"]
WORDS = {  # one, several
    "locked": ("Locked 1 file, as ransomware does", "Locked {} files, as ransomware does"),
    "startup": ("Set itself to start with the computer", "Set itself to start with the computer in {} ways"),
    "contacts": ("Tried to contact 1 internet address", "Tried to contact {} internet addresses"),
    "deleted": ("Deleted 1 file", "Deleted {} files"),
    "changed": ("Created or changed 1 file", "Created or changed {} files"),
    "programs": ("Started 1 other program", "Started {} other programs"),
}


def secret(path):
    """Which kind of secret a file holds, or None."""
    return next((label for pattern, label, *_ in SECRETS if re.search(pattern, path)), None)


def technique(kind, value, count=1):
    """The ATT&CK technique an action belongs to, as (ID, name), or None."""
    tables = {"secrets": [(row[0], *row[2:]) for row in SECRETS], "startup": STARTUP, "programs": PROGRAMS}
    if kind in tables:
        return next(((number, name) for pattern, number, name in tables[kind] if re.search(pattern, value)), None)
    if kind == "contacts":
        return "T1071", "Application Layer Protocol"
    if kind == "locked":
        return "T1486", "Data Encrypted for Impact"
    if kind == "deleted" and count >= 5:
        return "T1485", "Data Destruction"
    return None


def sentence(kind, values):
    if kind == "secrets":
        return "Looked for your " + " and ".join(dict.fromkeys(filter(None, map(secret, values))))
    one, several = WORDS[kind]
    return one if len(values) == 1 else several.format(len(values))


def locked_files(actions):
    """Files replaced by a scrambled copy: the original goes and a longer name appears."""
    gone = {value for _, kind, value in actions if kind == "deleted"}
    made = {value for _, kind, value in actions if kind == "changed"}
    return {name: copy for copy in made for name in [copy.rpartition(".")[0]] if name in gone}


def steps(actions, start=0.0):
    """Put actions (time, kind, value) in order, with runs of the same kind as one step."""
    locked = locked_files(actions) if len(locked_files(actions)) >= 3 else {}
    done = []
    for moment, kind, value in sorted(actions, key=lambda action: action[0]):
        if kind == "deleted" and value in locked:
            kind = "locked"
        elif kind == "changed" and value in locked.values():
            continue
        if done and done[-1]["kind"] == kind:
            if value not in done[-1]["details"]:
                done[-1]["details"].append(value)
        elif kind == "locked" and any(step["kind"] == "locked" for step in done):
            # Locking files one by one goes with starting the tool that does it.
            next(step for step in done if step["kind"] == "locked")["details"].append(value)
        else:
            done.append({"after": round(max(0.0, moment - start), 1), "kind": kind, "details": [value]})
    for step in done:
        step["text"] = sentence(step["kind"], step["details"])
        found = [technique(step["kind"], value, len(step["details"])) for value in step["details"]]
        step["techniques"] = [list(item) for item in dict.fromkeys(filter(None, found))]
    return done


STYLE = """
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:#0b0d20;color:#f1f1ff;font:16px/1.5 Inter,system-ui,sans-serif}
main{max-width:760px;margin:auto;padding:40px 20px}h1{margin:0 0 4px;overflow-wrap:anywhere}p{color:#b6b8da}
ol{list-style:none;margin:32px 0;padding:0 0 0 22px;border-left:2px solid #6a2bf0}li{position:relative;margin:0 0 26px}
li:before{content:"";position:absolute;left:-30px;top:7px;width:14px;height:14px;border-radius:50%;background:#8a3bff;border:3px solid #0b0d20}
time{color:#b99bff;font-variant-numeric:tabular-nums}h2{font-size:1.1rem;margin:2px 0 6px}
code{display:block;color:#cfd0ee;font-size:.86rem;overflow-wrap:anywhere}.t{display:inline-block;margin:0 6px 8px 0;padding:2px 10px;border-radius:99px;background:#2b2c60;color:#dcd0ff;font-size:.82rem}
@media print{:root{color-scheme:light}body{background:#fff;color:#111}p,code{color:#333}.t{background:#eee;color:#333}li:before{border-color:#fff}}
"""


def page(report):
    """The report as one web page that needs nothing else. Everything in it came from the file, so it is escaped."""
    safe = html.escape
    rows = []
    for step in report.steps:
        names = "".join(f'<span class="t">{safe(number)} {safe(name)}</span>' for number, name in step["techniques"])
        more = len(step["details"]) - 50
        details = "".join(f"<code>{safe(value)}</code>" for value in step["details"][:50])
        details += f"<code>and {more} more</code>" if more > 0 else ""
        rows.append(f'<li><time>{step["after"]:.1f} s</time><h2>{safe(step["text"])}</h2>{names}{details}</li>')
    ending = "It was still running when the time was up." if report.stopped else ""
    notes = "".join(f"<p>{safe(note)}</p>" for note in report.notes)
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<title>Attack Replay: {safe(report.name)}</title><style>{STYLE}</style><main><h1>{safe(report.name)}</h1>'
            f'<p>Attack Replay from the Cys Virus Lab, {datetime.now():%-d %B %Y, %H:%M}. Times count from when it started. {ending}</p>'
            f'{notes}<ol>{"".join(rows) or "<li><h2>Cys did not see it do anything</h2></li>"}</ol>'
            '<p>The labels are technique names from MITRE ATT&amp;CK, a public list of what attackers do. Normal programs do '
            'some of these things too. This shows what Cys saw, not proof that a file is safe.</p></main></html>')
