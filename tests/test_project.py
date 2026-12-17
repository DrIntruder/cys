"""Checks on the project files. They need no ISO and take a few seconds."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
IMAGE = ROOT / "config/includes.chroot_after_packages"


def test_every_wallpaper_setting_points_at_a_file_in_the_image():
    defaults = (IMAGE / "etc/dconf/db/local.d/00-cys").read_text()
    paths = re.findall(r"file://(/[^']+)", defaults)
    assert len(paths) == 3
    for path in paths:
        assert Image.open(IMAGE / path.lstrip("/")).size == (2560, 1440)


def test_os_release_keeps_the_fields_update_tools_read():
    text = (IMAGE / "usr/share/cys/os-release").read_text()
    fields = dict(line.split("=", 1) for line in text.splitlines())
    assert fields["ID"] == "cys"
    assert fields["ID_LIKE"] == "debian"
    assert fields["VERSION_CODENAME"] == "trixie"
    assert "Debian" not in fields["NAME"] + fields["PRETTY_NAME"]


def test_no_windows_line_endings():
    files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout.split()
    assert files
    assert [f for f in files if not f.endswith((".png", ".jpg")) and b"\r\n" in (ROOT / f).read_bytes()] == []


@pytest.fixture
def project(tmp_path):
    """A project with a stand-in for live-build's stock boot menu."""
    (tmp_path / "config").mkdir()
    shutil.copytree(ROOT / "branding", tmp_path / "branding")
    stock = tmp_path / "stock"
    for name, content in {
        "isolinux/isolinux.cfg": "include menu.cfg\ndefault vesamenu.c32\nprompt 0\ntimeout 0\n",
        "syslinux_common/splash.svg": "<svg>stock</svg>",
        "grub-pc/config.cfg": "set default=0\n",
        "grub-pc/splash.png": "stock",
        "grub-pc/live-theme/theme.txt": 'title-text: "Live"\n\titem_color = "#a8a8a8"\n\tselected_item_color= "#ffffff"\n',
    }.items():
        path = stock / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    return tmp_path


def prepare(project, stock="stock"):
    return subprocess.run([ROOT / "scripts/prepare_bootloaders.sh", stock], cwd=project,
                          capture_output=True, text=True)


def test_boot_menu_gets_the_cys_splash_and_a_timeout(project):
    result = prepare(project)
    assert (result.returncode, result.stdout) == (0, "")
    menu = project / "config/bootloaders"
    assert (menu / "syslinux_common/splash.svg").read_bytes() == (ROOT / "branding/splash.svg").read_bytes()
    assert (menu / "grub-pc/splash.png").read_bytes() == (ROOT / "branding/splash.png").read_bytes()
    bios = (menu / "isolinux/isolinux.cfg").read_text().splitlines()
    assert [line for line in bios if line.startswith("timeout")] == ["timeout 50"]
    assert (menu / "grub-pc/live-theme/theme.txt").read_text() == (
        'title-text: ""\n\titem_color = "#8a8aa8"\n\tselected_item_color = "#c193ff"\n')
    assert (menu / "grub-pc/config.cfg").read_text().endswith("set default=0\nset timeout=5\n")


def test_preparing_the_boot_menu_twice_changes_nothing(project):
    prepare(project)
    first = (project / "config/bootloaders/grub-pc/config.cfg").read_text()
    prepare(project)
    assert (project / "config/bootloaders/grub-pc/config.cfg").read_text() == first


def test_missing_menu_files_are_reported(project):
    shutil.rmtree(project / "stock/grub-pc")
    result = prepare(project)
    assert result.returncode == 0
    assert "::warning::" in result.stdout and "grub-pc/config.cfg" in result.stdout


def test_missing_stock_boot_menu_is_an_error(project):
    result = prepare(project, "nowhere")
    assert result.returncode == 1
    assert "nowhere not found" in result.stderr


def test_the_start_menu_pictures_are_in_the_image():
    theme = IMAGE / "usr/share/cys/boot-theme"
    for name in re.findall(r'"([\w-]+\.png)"', (theme / "theme.txt").read_text()):
        assert Image.open(theme / name).size == (1280, 800)
    assert Image.open(theme / "background.png").convert("RGB").getpixel((20, 780)) == (7, 10, 32)
    assert "/usr/share/cys/boot-theme/" in (IMAGE / "usr/libexec/cys-finish-install").read_text()


def test_the_passphrase_question_hides_the_disk_code(tmp_path):
    functions = tmp_path / "lib/cryptsetup/functions"
    functions.parent.mkdir(parents=True)
    functions.write_text('keyscriptarg="Please unlock disk $CRYPTTAB_NAME: "\n')
    subprocess.run([IMAGE / "etc/initramfs-tools/hooks/cys"], env={"DESTDIR": str(tmp_path), "PATH": "/usr/bin:/bin"}, check=True)
    assert functions.read_text() == 'keyscriptarg="Type your disk passphrase to start: "\n'


def test_the_installer_waits_for_slow_disks():
    import yaml
    settings = yaml.safe_load((IMAGE / "etc/calamares/settings.conf").read_text())
    steps = next(phase["exec"] for phase in settings["sequence"] if "exec" in phase)
    assert "umount" not in steps and steps[-1] == "shellprocess@unmount"
    for instance in settings["instances"]:
        job = yaml.safe_load((IMAGE / "etc/calamares/modules" / instance["config"]).read_text())
        assert job["timeout"] >= 900


def test_the_package_holds_the_apps_and_leaves_out_the_installer():
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_package
    inside = set(build_package.files())
    assert {"usr/bin/cys-center", "usr/lib/cys/cys/guard_js.py", "usr/libexec/cys-install-guard", "usr/lib/systemd/system/cys-watch.service"} <= inside
    assert not [name for name in inside if "calamares" in name or name.startswith(("etc/skel", "var", "usr/share/keyrings"))]
    assert "usr/libexec/cys-install" not in inside
    assert build_package.units("usr/lib/systemd/user") == ["cys-alarm.path", "cys-usage.service", "cys-week-ready.timer"]


def test_no_secret_key_is_in_the_project():
    for path in ROOT.rglob("*.asc"):
        assert "PRIVATE KEY" not in path.read_text(), path
