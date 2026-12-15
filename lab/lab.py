"""Temporary: look inside an existing ISO."""
import subprocess, sys
iso = sys.argv[1]
subprocess.run(["xorriso", "-osirrox", "on", "-indev", iso, "-extract", "/boot/grub", "g", "-extract", "/isolinux", "i"], stderr=subprocess.DEVNULL)
subprocess.run("chmod -R u+w g i; ls g i; for f in g/grub.cfg g/config.cfg g/theme.cfg i/live.cfg i/menu.cfg i/isolinux.cfg i/install.cfg; do echo \"=== $f\"; cat $f; done", shell=True)
