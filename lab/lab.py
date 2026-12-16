"""Temporary: find out why the ARM machine stops answering."""
import os, subprocess, sys, tempfile, threading, time, shutil
from pathlib import Path
sys.path.insert(0, "scripts")
import boot_test as b, install_test as t
t.slow = 1
iso = Path(sys.argv[1]).resolve()
def trial(name, uefi, disk):
    w = Path(tempfile.mkdtemp(dir=".")).resolve(); k, i = b.extract_kernel(iso, w / "live")
    p = b.PLATFORMS["arm64"]; a = [*b.disc(iso)]
    if disk:
        subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", str(w / "d"), "40G"]); a += ["-drive", f"if=none,id=disk,file={w}/d,format=qcow2,cache=unsafe", "-device", "virtio-blk-pci,drive=disk"]
    if uefi:
        shutil.copy(p["uefi"][1], w / "v"); a += ["-drive", f"if=pflash,format=raw,readonly=on,file={p['uefi'][0]}", "-drive", f"if=pflash,format=raw,file={w}/v"]
    a += ["-kernel", str(k), "-initrd", str(i), "-append", "boot=live components username=harry user-fullname=harry hostname=cys systemd.debug_shell=ttyAMA0", "-serial", f"unix:{w}/s,server=on,wait=off"]
    started = time.time(); say = lambda *x: print(name, round(time.time() - started), *x, flush=True)
    with b.Machine(p, a, w) as m:
        sh = b.SerialShell(m.connect(w / "s"), True); say("shell", sh.wait_ready(900))
        done = []
        def work():
            for n in range(28):
                try:
                    r = sh.run("uptime; pgrep -c gnome-shell; ps -eo pcpu,comm --sort=-pcpu | sed -n 2,4p | tr '\n' ' '", 60); say("serial", r[0], r[1][-160:].replace("\n", " "))
                    s = time.time(); m.screenshot(); say("picture took", round(time.time() - s, 1))
                except Exception as e: say("error", repr(e))
                done.append(time.time()); time.sleep(20)
        th = threading.Thread(target=work, daemon=True); th.start(); last = time.time()
        while th.is_alive() and time.time() - started < 1500:
            time.sleep(5)
            if time.time() - (done[-1] if done else last) > 200:
                say("STUCK"); print(subprocess.run(["sudo", "env", "DEBUGINFOD_URLS=https://debuginfod.ubuntu.com", "gdb", "-batch", "-iex", "set debuginfod enabled on", "-ex", "thread apply all bt 25", "-p", str(m.process.pid)], capture_output=True, text=True, timeout=400).stdout[-9000:], flush=True); break
ths = [threading.Thread(target=trial, args=x) for x in (("uefi", True, False), ("disk", False, True))]
[x.start() for x in ths]; [x.join() for x in ths]; os._exit(0)
