"""Temporary: run the install test on an existing ISO and show the pictures."""
import base64, io, subprocess, sys
from pathlib import Path
from PIL import Image
code = subprocess.run(["timeout", "-s", "ABRT", "840", sys.executable, "-X", "faulthandler", "-u", "scripts/install_test.py", sys.argv[1], "--architecture", "arm64", "--slow", "8"]).returncode
print(subprocess.run("ps aux | grep -E 'qemu|CPU' | cut -c1-200; ls -la tmp*/ install-test; P=$(pgrep -f qemu-system | head -1); for t in /proc/$P/task/*; do echo $(cat $t/comm) $(cat $t/wchan) $(cut -d' ' -f3 $t/stat); done", shell=True, capture_output=True, text=True).stdout)
subprocess.run("pkill qemu-system", shell=True)
for f in sorted(Path("install-test").glob("*.png")):
    d = io.BytesIO(); Image.open(f).convert("RGB").save(d, "JPEG", quality=72); t = base64.b64encode(d.getvalue()).decode()
    for i in range(0, len(t), 4000): print(f"IMG|{f.stem}|{t[i:i+4000]}", flush=True)
for f in sorted(Path("install-test").glob("*.log")): print("=====", f); print(f.read_text())
sys.exit(code)
