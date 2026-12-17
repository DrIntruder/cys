
# Cys Install Guard. Python reads this file each time it starts, so it does
# nothing unless pip is involved, and a problem in it never stops Python.
try:
    import sys as _sys
    if any("pip" in _word for _word in _sys.orig_argv[1:6]):
        with open("/usr/share/cys/sitecustomize.py") as _file:
            exec(_file.read())
except Exception:
    pass
