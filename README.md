# Cys

A Linux system that protects an ordinary person's computer from the moment it is installed, with nothing to configure.
It is based on Debian 13 and uses the GNOME desktop.

**Status: beta.** Cys runs from its ISO and can be installed on a whole disk. Every build is installed and started in a
virtual machine, but it has had little use on real computers. Installing it erases the whole disk, so try it in a virtual
machine first and keep a copy of anything important somewhere else.

## Download

Get Cys from the [Releases page](https://github.com/DrIntruder/cys/releases/latest). No account is needed.

| Your computer | File |
| --- | --- |
| Windows or Linux PC, or an older Intel Mac | `cys-…-amd64.iso` |
| Mac with an Apple chip (M1 or later), in a virtual machine | `cys-…-arm64.iso` |

To check that the download is complete and unchanged, compare its fingerprint with the one in `SHA256SUMS`:

| On | Run |
| --- | --- |
| Linux | `sha256sum -c SHA256SUMS --ignore-missing` |
| Mac | `shasum -a 256 -c SHA256SUMS --ignore-missing` |
| Windows (PowerShell) | `Get-FileHash cys-…-amd64.iso`, then compare it by eye |

When `SHA256SUMS.asc` is there too, it proves the fingerprints came from the Cys project:
`gpg --verify SHA256SUMS.asc`, after `gpg --import cys-updates.asc` from the
[updates folder](https://github.com/DrIntruder/cys/tree/main/updates).

To put Cys on a USB stick for a real PC, use [balenaEtcher](https://etcher.balena.io/) or
[Rufus](https://rufus.ie/) and choose the `amd64` file.

## What protects you

| Protection | What it does |
| --- | --- |
| Disk encryption | Nobody can read a lost or stolen computer's disk without the passphrase |
| Update rollback | Choose **Go back to before an update** in the start-up menu if an update breaks something |
| File Time Machine | Brings back earlier versions of your files |
| Scam guard | Asks before a pasted terminal command that looks like a common scam |
| USB lock | Refuses new USB drives at the sign-in screen and while the screen is locked. A new keyboard still works at the sign-in screen. If a drive was refused, sign in, then plug it in again |
| Site blocking | Looks up websites through Quad9, which refuses known malicious ones |
| Firewall, AppArmor and automatic security updates | On from the start |
| Password manager and ad blocker | KeePassXC and uBlock Origin, already set up in Firefox |
| Virus Lab | Runs a suspicious file or Python package in a throwaway virtual machine and replays what it did, step by step |
| Install Guard | Looks inside Python and npm packages before they are installed, and asks if something looks wrong |
| Decoy alarm | Freezes a program that opens fake passwords, keys or photos, and stops earlier versions of your files being tidied away |
| Panic key | **Ctrl+Alt+P** goes offline, locks the screen and keeps a copy of your files |
| Undo an App | Shows what an app changed, and removes it |
| Weekly Safety Report | Shows which apps used your camera, microphone and internet |

Open **Cys Center** to see whether each one is working.

## Build it on GitHub

Anyone can build their own Cys from this project.

1. Create a **public** repository on GitHub and put these files in it.
2. Open the **Actions** tab. The **Build Cys** run starts by itself after each push to `main`.
3. When it finishes, open the run and download the ISO for your computer
   at the bottom of the page.

| Your computer | Download |
| --- | --- |
| Windows or Linux PC, or an older Intel Mac | **cys-iso-amd64** |
| Mac with an Apple chip (M1 or later) | **cys-iso-arm64** |

The run also starts each ISO in a virtual machine, installs it, and checks the result. The **boot-test** and
**install-test** downloads hold the screenshots, and the **build-log** downloads hold the full logs if something fails.

## Try it on a PC with VirtualBox

Download the `amd64` file, then create a virtual machine:

| Setting | Value |
| --- | --- |
| ISO image | the `amd64` file, with unattended installation skipped |
| Type and version | Linux, Debian (64-bit) |
| Memory | 4096 MB |
| Processors | 2 |
| Enable EFI | On |
| Hard disk | None to try it, 40 GB to install it |
| Display | 128 MB of video memory, VMSVGA, 3D acceleration on |

## Try it on an Apple chip Mac with VMware Fusion

1. Download the `arm64` file.
2. Choose **File > New**, then **Install from disc or image**, and select it.
3. For the operating system, choose **Linux**, then the newest **Debian 64-bit Arm** in the list.
4. Before starting it, open the settings and give it 4096 MB of memory and 2 processors.

## Install it

**This erases the whole disk.** Back up first, and try it in a virtual machine before a real computer.

1. The computer must start with UEFI. Nearly all made since 2012 can.
2. Open **Install Cys** on the desktop and follow the steps.
3. Choose a disk passphrase you will remember. Without it, nobody can open the disk, including you.
4. After the restart, open **Cys Center**, create a recovery key, and keep it on paper away from the computer.

Earlier versions of files are on the same disk, so they do not replace a backup. Cys Center helps you set one up.

## Signing in

The system on the ISO signs in by itself. If you are asked, the user is `harry` and the password is `live`. Nothing is saved when the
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

## Test a Python package

In the Virus Lab, choose a `.whl` or `.tar.gz` file. Cys installs it without internet, loads it, and shows an **Attack Replay**
with technique names from MITRE ATT&CK. **Save Report** writes it as a web page. Other packages it needs are not installed, so
some of its code may not run. The report says when that happens.

Outside the Virus Lab, Install Guard checks packages as you install them. It covers `pip` in a terminal, a script or a virtual
environment, and what you type in a terminal for `uv`, `npm`, `npx`, `pnpm add`, `yarn add`, and `pip` from conda or pyenv. It does
not cover `conda install`. To skip it once, run `CYS_INSTALL_GUARD=off pip install name`.

To add another scanner, such as your own, write a function in `usr/lib/cys/cys/guard.py` that takes a file and returns reasons,
and add it to `SCANNERS`.

## Security testing with Kali Box

Kali Box is in the start menu of an installed Cys. It downloads Kali Linux into a container with its own home folder. The only
folder it shares with you is `KaliBox`. From the same window you can start OWASP Juice Shop and WebGoat, two websites made to
be attacked. Only your own computer can reach them.

Wi-Fi attacks need direct access to the network adapter, so they do not work from Kali Box. Only test what you own or have
written permission to test.

## Updates

Cys installs Debian's security updates by itself. It can also update the apps made for Cys, such as Cys Center and the Virus Lab,
but only after the project's owner makes a signing key. Until then, those apps change only with a new ISO. The steps are in
[updates/README.md](updates/README.md).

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

## Licence and source code

Cys's own files are free software under the [GNU General Public License, version 3 or later](LICENSE).

Each ISO also holds software from Debian and many other projects, each under its own licence. The licences are in
`/usr/share/doc/*/copyright` on a running Cys. Every release offers the source code of all of it: the files named
`cys-…-source.tar.part…` on the Releases page. Join and unpack them with `cat cys-*-source.tar.part* | tar -x`.

Cys is based on *Debian*, but it is an independent project. It is not part of Debian, and Debian does not endorse it.
*Debian* is a registered trademark of Software in the Public Interest, Inc.
