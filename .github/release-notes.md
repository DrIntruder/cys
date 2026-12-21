**Cys VERSION is a beta.** It has been installed and tested in virtual machines on every build, but it has had little use on real computers. **Installing it erases the whole disk you choose.** Try it in a virtual machine first, and keep a copy of anything important somewhere else.

## Which file

| Your computer | Download |
| --- | --- |
| Windows or Linux PC, or an older Intel Mac | `cys-VERSION-amd64.iso` |
| Mac with an Apple chip (M1 or later), in VMware Fusion or UTM | `cys-VERSION-arm64.iso` |

Setup steps for VirtualBox, VMware Fusion and real PCs are in the [README](https://github.com/DrIntruder/cys#readme).

## Check your download

`SHA256SUMS` holds the fingerprint of each ISO. On Linux run `sha256sum -c SHA256SUMS --ignore-missing`, and on a Mac `shasum -a 256 -c SHA256SUMS --ignore-missing`.
SIGNED

## What it protects, and what it cannot

Cys makes common attacks much harder: stolen laptops, ransomware, fake download pages, bad Python and npm packages, and unknown USB drives. It cannot stop every attack, and no system can. Keep backups and updates on.

UPDATES

## Source code

`cys-VERSION-source.tar.part…` holds the source code of all the Debian software in these ISO files. Join and unpack the parts with `cat cys-VERSION-source.tar.part* | tar -x`. Cys's own source code is in the **Source code** downloads below. Cys's own files are under the GNU GPL, version 3 or later.

Cys is based on *Debian*, but it is an independent project. It is not part of Debian, and Debian does not endorse it. *Debian* is a registered trademark of Software in the Public Interest, Inc.
