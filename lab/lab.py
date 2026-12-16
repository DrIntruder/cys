import subprocess, sys
print(subprocess.run(["bash","-c",r'''
sudo mkdir -p /m /s; sudo mount -o loop,ro "$0" /m; sudo mount -o loop,ro /m/live/filesystem.squashfs /s
cat /s/usr/share/initramfs-tools/hooks/plymouth
echo =====; cat /s/etc/plymouth/plymouthd.conf /s/usr/share/plymouth/plymouthd.defaults; ls -la /s/usr/share/plymouth/themes /s/usr/share/plymouth/themes/cys /s/usr/share/plymouth/themes/spinner | grep -vE 'animation|throbber'; cat /s/usr/share/plymouth/themes/cys/cys.plymouth
echo =====; grep -n "unlock disk" -r /s/usr/lib/cryptsetup /s/usr/share/initramfs-tools; grep -n "tries" -r /s/usr/share/initramfs-tools/scripts/local-top/cryptroot
echo =====; which lsinitramfs || sudo apt-get install -y initramfs-tools-core >/dev/null; lsinitramfs /s/boot/initrd.img-* | grep -iE 'plymouth' | grep -vE 'animation|throbber'
echo =====; cat /s/etc/grub.d/05_debian_theme | head -60; ls -la /s/etc/grub.d /s/usr/share/grub /s/usr/bin/os-prober; find /m/boot/grub -name '*.txt' | xargs -I{} sh -c 'echo {}; cat {}'
''', sys.argv[1]], capture_output=True, text=True).stdout)
