"""Kali Box and the practice targets: containers that run as the signed-in person, apart from their own files."""
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

NAME, NETWORK = "kali-box", "cys-practice"
IMAGE = "docker.io/kalilinux/kali-rolling:latest"
SHARED = Path.home() / "KaliBox"
SETS = {"small": ["nmap", "netcat-traditional", "curl", "whatweb", "nikto", "gobuster", "sqlmap", "hydra", "john", "wordlists"],
        "top10": ["kali-tools-top10", "wordlists"], "none": []}
TARGETS = {  # name: image, port, path, title, words
    "juice-shop": ("docker.io/bkimminich/juice-shop:latest", 3000, "/", "OWASP Juice Shop",
                   "A pretend online shop full of mistakes to find"),
    "webgoat": ("docker.io/webgoat/webgoat:latest", 8080, "/WebGoat", "OWASP WebGoat", "Lessons that explain each kind of attack"),
}


def podman(*arguments, **options):
    # With this variable set, Podman ties a box to the service that started it, and the box stops when that ends.
    free = {name: value for name, value in os.environ.items() if name != "INVOCATION_ID"}
    return subprocess.run(["podman", *map(str, arguments)], env=free, **options)


def ask(*arguments):
    try:
        done = podman(*arguments, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def state(name=NAME):
    """running, stopped, or None if it was never set up."""
    said = ask("container", "inspect", "-f", "{{.State.Status}}", name)
    return None if said is None else "running" if said == "running" else "stopped"


def network():
    if ask("network", "inspect", NETWORK) is None:
        podman("network", "create", NETWORK, check=True, stdout=subprocess.DEVNULL)


def screen():
    """The folder that carries the key to the screen into Kali Box, so its windows can open."""
    folder = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "cys-kali"
    folder.mkdir(mode=0o700, exist_ok=True)
    key = os.environ.get("XAUTHORITY")
    if key and Path(key).exists():
        shutil.copy(key, folder / "xauth")
    return folder


def setup(tools="small"):
    """Download Kali and make the box. The person's own folders are not shared, except KaliBox."""
    network()
    SHARED.mkdir(exist_ok=True)
    if state() is None:
        podman("pull", IMAGE, check=True)
        podman("create", "--name", NAME, "--hostname", "kali", "--network", NETWORK, "--init",
               "--cap-add", "NET_RAW,NET_ADMIN", "-v", f"{SHARED}:/root/KaliBox", "-v", f"{screen()}:/run/cys-screen",
               "-v", "/tmp/.X11-unix:/tmp/.X11-unix:ro", "-e", "DISPLAY=:0", "-e", "XAUTHORITY=/run/cys-screen/xauth",
               "-w", "/root", IMAGE, "sleep", "infinity", check=True, stdout=subprocess.DEVNULL)
    start()
    if SETS[tools]:
        podman("exec", "-e", "DEBIAN_FRONTEND=noninteractive", NAME, "sh", "-c",
               "apt-get update && apt-get install -y --no-install-recommends " + " ".join(SETS[tools]), check=True)


def start():
    screen()
    if state() != "running":
        podman("start", NAME, check=True, stdout=subprocess.DEVNULL)


def remove():
    """Delete the box. What is in the KaliBox folder stays."""
    podman("rm", "--force", "--time", "2", NAME, check=True, stdout=subprocess.DEVNULL)


def start_target(name):
    """Start a practice website. Only this computer and Kali Box can reach it."""
    image, port, *_ = TARGETS[name]
    network()
    podman("run", "--detach", "--replace", "--name", name, "--hostname", name, "--network", NETWORK,
           "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "-p", f"127.0.0.1:{port}:{port}", image,
           check=True, stdout=subprocess.DEVNULL)
    answers(address(name))


def answers(page, patience=90):
    """Wait until a website that just started is ready, so that Open does not show an error."""
    until = time.monotonic() + patience
    while time.monotonic() < until:
        try:
            urllib.request.urlopen(page, timeout=5).close()
            return True
        except OSError:
            time.sleep(1)
    return False


def stop_target(name):
    podman("rm", "--force", "--time", "2", name, check=True, stdout=subprocess.DEVNULL)


def address(name):
    _image, port, path, *_ = TARGETS[name]
    return f"http://127.0.0.1:{port}{path}"
