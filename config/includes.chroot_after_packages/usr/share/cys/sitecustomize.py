
# Cys Install Guard: look inside packages before "pip install" runs them. Python
# reads this file each time it starts, so it does nothing unless pip was asked to
# install something, and a problem in it never stops Python.
try:
    import sys as _sys
    _words = list(getattr(_sys, "orig_argv", []))
    if any("pip" in _word for _word in _words[1:6]):
        import os as _os
        import re as _re
        for _at, _word in enumerate(_words[1:6], 1):
            if (_word in ("pip", "pip3") and _words[_at - 1] == "-m") or _re.fullmatch(r".*/pip[\d.]*", _word):
                _rest = _words[_at + 1:]
                _command = next((_part for _part in _rest if not _part.startswith("-")), "")
                _off = (_os.environ.get("CYS_INSTALL_GUARD") == "off" or _os.path.exists("/run/cys/virus-lab-on")
                        or _os.path.exists(_os.path.expanduser("~/.config/cys/install-guard-off")))
                if _command == "install" and not _off and _os.access("/usr/libexec/cys-install-guard", _os.X_OK):
                    import subprocess as _subprocess
                    _status = _subprocess.call(["/usr/bin/python3", "-I", "/usr/libexec/cys-install-guard", _sys.executable,
                                                *_rest[_rest.index("install"):]])
                    if _status:
                        _sys.stdout.flush()
                        _os._exit(_status)
                break
except Exception:
    pass
