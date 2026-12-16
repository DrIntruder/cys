"""Temporary: run the install test on an existing ISO and show the pictures."""
import base64, io, subprocess, sys
from pathlib import Path
from PIL import Image
code = subprocess.run([sys.executable, "-u", *(["scripts/install_test.py", sys.argv[1], "--slow", "4"] if sys.argv[2] == "install" else ["scripts/boot_test.py", sys.argv[1], "--timeout", "2400"]), "--architecture", "arm64"]).returncode
for f in sorted(Path("install-test").glob("*.png")):
    d = io.BytesIO(); Image.open(f).convert("RGB").save(d, "JPEG", quality=72); t = base64.b64encode(d.getvalue()).decode()
    for i in range(0, len(t), 4000): print(f"IMG|{f.stem}|{t[i:i+4000]}", flush=True)
for f in sorted(Path("install-test").glob("*.log")): print("=====", f); print(f.read_text())
sys.exit(code)
