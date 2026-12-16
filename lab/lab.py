import base64, io
from pathlib import Path
from PIL import Image
for f in sorted(Path("install-test").glob("*.png")):
    if not f.stem.startswith(("menu", "go", "installed", "start", "install-1", "install-4")): continue
    d = io.BytesIO(); Image.open(f).convert("RGB").save(d, "JPEG", quality=72); t = base64.b64encode(d.getvalue()).decode()
    for i in range(0, len(t), 4000): print(f"IMG|{f.stem}|{t[i:i+4000]}", flush=True)
print(Path("install-test/installed-files.log").read_text())
