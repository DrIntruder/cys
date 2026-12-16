"""Temporary: run the install test on an existing ISO and show the pictures."""
import base64, io, subprocess, sys
from pathlib import Path
from PIL import Image
import threading, time
def look():
    time.sleep(60)
    while True:
        time.sleep(60)
        new = [f for f in Path(".").glob("tmp*/screen.ppm")]
        if new and time.time() - new[0].stat().st_mtime > 200 and subprocess.run(["pgrep", "qemu-system"], stdout=-3).returncode == 0:
            print("STUCK", subprocess.run("sudo env DEBUGINFOD_URLS=https://debuginfod.ubuntu.com gdb -batch -iex 'set debuginfod enabled on' -ex 'thread apply all bt 20' -p $(pgrep qemu-system | head -1)", shell=True, capture_output=True, text=True).stdout[-9000:], flush=True); return
threading.Thread(target=look, daemon=True).start()
code = subprocess.run([sys.executable, "-u", "scripts/install_test.py", sys.argv[1], "--architecture", "arm64", "--slow", "4"]).returncode
for f in sorted(Path("install-test").glob("*.png")):
    d = io.BytesIO(); Image.open(f).convert("RGB").save(d, "JPEG", quality=72); t = base64.b64encode(d.getvalue()).decode()
    for i in range(0, len(t), 4000): print(f"IMG|{f.stem}|{t[i:i+4000]}", flush=True)
for f in sorted(Path("install-test").glob("*.log")): print("=====", f); print(f.read_text())
sys.exit(code)
