import base64, io, shutil, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, "scripts")
import boot_test as b
iso = Path(sys.argv[1]); platform = b.PLATFORMS["amd64"]
def show(machine, name):
    data = io.BytesIO(); machine.screenshot().save(data, "JPEG", quality=80); text = base64.b64encode(data.getvalue()).decode()
    for i in range(0, len(text), 4000): print(f"IMG|{name}|{text[i:i+4000]}", flush=True)
import subprocess
subprocess.run(["xorriso","-osirrox","on","-indev",str(iso),"-extract","/boot/grub/live-theme","t"],stderr=subprocess.DEVNULL); subprocess.run("cat t/theme.txt",shell=True)
for fw in ("uefi",):
  with tempfile.TemporaryDirectory() as work:
    args = b.disc(iso, start_from=True)
    if fw == "uefi":
        code, variables = platform["uefi"]; variables = shutil.copy(variables, work)
        args += ["-drive", f"if=pflash,format=raw,readonly=on,file={code}", "-drive", f"if=pflash,format=raw,file={variables}"]
    with b.Machine(platform, args, work) as m:
        for _ in range(60):
            time.sleep(.5)
            if m.screenshot().getcolors(60) is None: break
        time.sleep(.6)
        m.press("up"); time.sleep(.6); m.press("home"); time.sleep(.4); [m.press("down") or time.sleep(.5) for _ in range(2)]
        show(m, f"{fw}-1-menu"); m.press("ret"); time.sleep(75); show(m, f"{fw}-2-desktop")
