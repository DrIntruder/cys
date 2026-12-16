"""Checks on the boot test itself: it must be able to say no."""
import shutil
import socket
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import boot_test  # noqa: E402


@pytest.fixture
def shell():
    """A SerialShell talking to a real shell on this computer."""
    ours, theirs = socket.socketpair()
    process = subprocess.Popen(["bash", "--norc"], stdin=theirs, stdout=theirs, stderr=subprocess.DEVNULL)
    theirs.close()
    yield boot_test.SerialShell(ours)
    process.kill()
    process.wait()
    ours.close()


def test_shell_returns_status_and_output(shell):
    assert shell.wait_ready(10)
    assert shell.run("echo one; echo two") == (0, "one\ntwo")
    assert shell.run("false") == (1, "")


def test_a_silent_machine_is_not_ready():
    ours, theirs = socket.socketpair()
    # A port that only echoes must not look like a shell.
    threading.Thread(target=lambda: theirs.sendall(theirs.recv(4096)), daemon=True).start()
    assert not boot_test.SerialShell(ours).wait_ready(1)


def test_a_talkative_machine_is_never_kept_waiting():
    ours, theirs = socket.socketpair()
    shell = boot_test.SerialShell(ours)
    writer = threading.Thread(target=theirs.sendall, args=(b"message\n" * 500_000,), daemon=True)
    writer.start()
    writer.join(20)
    assert not writer.is_alive()
    assert shell._read_until("message", 1)


def test_checks_are_retried_until_they_pass(shell, tmp_path):
    shell.wait_ready(10)
    flag = tmp_path / "flag"
    check = ("slow start", f"test -e {flag} || {{ touch {flag}; false; }}")
    assert boot_test.run_checks(shell, [check], timeout=10, pause=0) == []


def test_failing_checks_are_reported(shell):
    shell.wait_ready(10)
    checks = [("fine", "true"), ("broken", "echo why; false")]
    assert boot_test.run_checks(shell, checks, timeout=0, pause=0) == [("broken", "why")]


@pytest.mark.parametrize("size", [(1280, 800), (1024, 768), (1920, 1080)])
def test_desktop_with_a_taskbar_is_recognised(size):
    wallpaper = Image.open(boot_test.WALLPAPER).convert("RGB")
    scale = max(size[0] / wallpaper.width, size[1] / wallpaper.height)
    big = wallpaper.resize((round(wallpaper.width * scale), round(wallpaper.height * scale)))
    left, upper = (big.width - size[0]) // 2, (big.height - size[1]) // 2
    screen = big.crop((left, upper, left + size[0], upper + size[1]))
    ImageDraw.Draw(screen).rectangle((0, size[1] - 48, *size), fill="black")
    assert boot_test.match_fraction(screen, wallpaper) > 0.95


@pytest.mark.parametrize("colour", ["black", "#0d242c", "#12303a", "#2e3436", "white"])
def test_plain_screens_are_not_a_desktop(colour):
    wallpaper = Image.open(boot_test.WALLPAPER)
    assert boot_test.match_fraction(Image.new("RGB", (1280, 800), colour), wallpaper) < 0.6


def test_boot_menu_is_not_a_desktop():
    wallpaper = Image.open(boot_test.WALLPAPER)
    splash = Image.open(boot_test.ROOT / "branding/splash.png")
    assert boot_test.match_fraction(splash, wallpaper) < 0.6


@pytest.mark.parametrize("name", boot_test.PLATFORMS)
@pytest.mark.parametrize("start_from", [False, True])
def test_qemu_accepts_the_machine(name, start_from, tmp_path):
    platform = boot_test.PLATFORMS[name]
    if not shutil.which(platform["qemu"][0]):
        pytest.skip(f"{platform['qemu'][0]} is not installed")
    iso, kernel = tmp_path / "disc.iso", tmp_path / "kernel"
    iso.write_bytes(bytes(2 ** 20))
    arguments = boot_test.disc(iso, start_from)
    if not start_from:  # the system check starts a kernel directly
        kernel.write_bytes(bytes(2 ** 16))
        arguments += ["-kernel", str(kernel)]
    with boot_test.Machine(platform, arguments, tmp_path) as machine:
        assert machine.command_qmp("query-status")["status"] == "running"


@pytest.mark.parametrize("processor, usable, fast", [
    ("x86_64", True, True), ("x86_64", False, False), ("aarch64", True, False)])
def test_hardware_virtualisation_is_used_only_when_possible(processor, usable, fast, monkeypatch):
    monkeypatch.setattr(boot_test.os, "uname", lambda: type("Name", (), {"machine": processor}))
    monkeypatch.setattr(boot_test.os, "access", lambda *_: usable)
    assert ("-enable-kvm" in boot_test.accelerator(boot_test.PLATFORMS["amd64"])) is fast
