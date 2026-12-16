"""Fake secrets. No honest program has a reason to open them, so opening one is a warning."""
import base64
import os
from pathlib import Path


def ssh_key():
    body = base64.encodebytes(b"openssh-key-v1\0" + os.urandom(1800)).decode()
    return f"-----BEGIN OPENSSH PRIVATE KEY-----\n{body}-----END OPENSSH PRIVATE KEY-----\n".encode()


def cloud_key():
    return ("[default]\naws_access_key_id = AKIA" + base64.b32encode(os.urandom(10)).decode()
            + "\naws_secret_access_key = " + base64.b64encode(os.urandom(30)).decode() + "\n").encode()


def accounts():
    lines = ["site,user,password"]
    lines += [f"{site},me,{base64.b32encode(os.urandom(8)).decode().lower()}" for site in ("email", "bank", "savings")]
    return "\n".join(lines).encode() + b"\n"


def picture():
    return bytes.fromhex("ffd8ffe000104a46494600010101004800480000") + os.urandom(40_000) + b"\xff\xd9"


# Names are hidden from Files. The ones in folders sort first, so a program that
# goes through everything in order meets them before the real files.
FILES = {".ssh/id_rsa_old": ssh_key, ".aws/credentials": cloud_key, ".config/accounts-old.csv": accounts,
         "Documents/.0-accounts.csv": accounts, "Pictures/.0-family.jpg": picture}
FOLDERS = {".ssh": 0o700, ".aws": 0o700, ".config": 0o700}  # made if they are missing


def plant(home):
    """Add the fake files a home folder does not have yet. Never replaces anything."""
    added = []
    for name, content in FILES.items():
        path = Path(home) / name
        folder = name.split("/")[0]
        if folder in FOLDERS:
            path.parent.mkdir(mode=FOLDERS[folder], exist_ok=True)
        if not path.parent.is_dir() or os.path.lexists(path):
            continue
        try:
            with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as file:
                file.write(content())
            added.append(path)
        except FileExistsError:
            pass
    return added
