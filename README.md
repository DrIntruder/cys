# Cys

A Linux system that protects an ordinary person's computer from the moment it is installed, with nothing to configure.
It is based on Debian 13 and uses the GNOME desktop.

**Status: alpha, live system only.** The firewall, scam guard and Cys Center work. Cys cannot be installed yet, so disk
encryption, automatic updates and AppArmor are not active. Do not rely on it to protect anything.

## Build it on GitHub

1. Create a **public** repository on GitHub and put these files in it.
2. Open the **Actions** tab. The **Build Cys** run starts by itself after each push to `main`.
3. When it finishes, open the run and download the ISO for your computer
   at the bottom of the page.

| Your computer | Download |
| --- | --- |
| Windows or Linux PC, or an older Intel Mac | **cys-iso-amd64** |
| Mac with an Apple chip (M1 or later) | **cys-iso-arm64** |

The run also starts each ISO in a virtual machine and checks that the desktop appears. The **boot-test** downloads hold
the screenshots, and the **build-log** downloads hold the full logs if something fails.

## Try it on a PC with VirtualBox

Unzip `cys-iso-amd64`, then create a virtual machine:

| Setting | Value |
| --- | --- |
| ISO image | `cys-1-alpha-amd64.iso`, with unattended installation skipped |
| Type and version | Linux, Debian (64-bit) |
| Memory | 4096 MB |
| Processors | 2 |
| Enable EFI | On |
| Hard disk | None needed |
| Display | 128 MB of video memory, VMSVGA, 3D acceleration on |

## Try it on an Apple chip Mac with VMware Fusion

1. Unzip `cys-iso-arm64`.
2. Choose **File > New**, then **Install from disc or image**, and select `cys-1-alpha-arm64.iso`.
3. For the operating system, choose **Linux**, then the newest **Debian 64-bit Arm** in the list.
4. Before starting it, open the settings and give it 4096 MB of memory and 2 processors.

## Signing in

Cys signs in by itself. If you are asked, the user is `harry` and the password is `live`. Nothing is saved when the
virtual machine shuts down.

## Test a virus in the Virus Lab

The Virus Lab is a start-up option with every protection off, so a file can do whatever it likes while Cys watches. It
opens only when Cys runs from its ISO inside a virtual machine. On a real computer the protections stay on.

1. In your virtual machine program, disconnect the network adapter and turn off shared folders, shared clipboard and USB
   sharing. Cys turns its own side off too, but a virus with full control could turn that back on.
2. Put the file on a disc image. On a Mac: `hdiutil makehybrid -iso -joliet -o sample.iso folder-with-the-file`.
   Attach it as a second CD drive.
3. Start the virtual machine and choose **Virus Lab** in the boot menu within five seconds.
4. Open **Virus Lab** from the start menu. Try the practice virus first. It is harmless and shows what a report looks like.
5. When you finish, choose **Wipe and Restart**.

A virtual machine is a strong wall, not a perfect one, and a quiet report does not prove a file is safe. Only test files
you are allowed to have.

## Build it on your own computer

This needs Linux with Docker, about 20 GB of free disk space and an internet connection:

```sh
docker run --rm --privileged -v "$PWD:/cys" -w /cys debian:trixie bash scripts/build.sh
```

The ISO appears in `out/`.

## Change it

| To change | Edit |
| --- | --- |
| Installed software | `config/package-lists/cys.list.chroot` |
| Desktop defaults | `config/includes.chroot_after_packages/etc/dconf/db/local.d/00-cys` |
| Name and version | `config/includes.chroot_after_packages/usr/share/cys/os-release` |
| Artwork | `branding/`, then run `branding/render.py` |

Run the quick checks with `python3 -m pytest tests`.

Cys is an independent project. It is not affiliated with or endorsed by Debian.
