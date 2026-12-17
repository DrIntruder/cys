import base64, io, sys
from pathlib import Path
from PIL import Image
for f in sorted(Path("install-test").rglob("*")):
    print("FILE", f, f.stat().st_size if f.is_file() else "")
    if f.suffix == ".png":
        d = io.BytesIO(); Image.open(f).convert("RGB").save(d, "JPEG", quality=72); t = base64.b64encode(d.getvalue()).decode()
        for i in range(0, len(t), 4000): print(f"IMG|{f.stem}|{t[i:i+4000]}", flush=True)
    elif f.is_file(): print(f.read_text(errors="replace")[-60000:])
