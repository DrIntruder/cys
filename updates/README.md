# Updates for Cys's own apps

Debian updates everything that comes from Debian. This folder lets an installed Cys also update the apps made for Cys, such as
Cys Center and the Virus Lab.

How it works:

1. `scripts/build_package.py` puts those apps in one Debian package, `cys-desktop`. The ISO installs the same package.
2. When a build of `main` passes every check, the **Publish updates** workflow signs the package and puts it on the `updates` branch.
3. An installed Cys looks there every day, checks the signature, and installs the newer version by itself.

**It is off until you make a signing key.** Whoever has that key can install anything on every Cys computer, so it must be yours,
and nobody else should make it for you.

## Turn it on

Do this once, on a computer with `git` and `gpg`. Cys has `gpg` already.

1. Run `bash scripts/make_update_key.sh`. It writes `updates/cys-updates.asc`, the public half, and `cys-updates-SECRET.asc`.
2. On GitHub, open **Settings**, **Secrets and variables**, **Actions**, **New repository secret**. Name it `CYS_UPDATE_KEY`, and
   paste everything in `cys-updates-SECRET.asc`.
3. Keep a copy of the secret file offline, such as on a USB stick in a drawer. Then delete it from the computer.
4. Commit only `updates/cys-updates.asc`.

Every ISO built after that trusts your key. A Cys installed from an older ISO has no key, so it has to be installed again.

If the secret half is ever lost or stolen, delete the GitHub secret, make a new key, and publish a new ISO.
