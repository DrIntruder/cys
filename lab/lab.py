import base64, io
from pathlib import Path
from PIL import Image
for f in sorted(Path("install-test").glob("*.png")):
    if f.stem.startswith("install-") and f.stem != "install-5-person": continue
    d = io.BytesIO(); Image.open(f).convert("RGB").save(d, "JPEG", quality=72); t = base64.b64encode(d.getvalue()).decode()
    for i in range(0, len(t), 4000): print(f"IMG|{f.stem}|{t[i:i+4000]}", flush=True)
