"""Open a file / reveal it in the file manager, reporting failure instead of hiding it."""

from __future__ import annotations

import os
import subprocess
import sys


def open_file(path: str) -> bool:
    """Open ``path`` with the system's default application. False if it cannot be done."""
    path = os.path.normpath(os.path.abspath(path))
    if not os.path.isfile(path):
        return False
    try:
        if sys.platform == "win32":
            os.startfile(path)                                   # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
        return True
    except OSError:
        return False


def reveal_command(path: str) -> list[str] | None:
    """Command that shows ``path`` selected in its folder (None when unsupported)."""
    path = os.path.normpath(os.path.abspath(path))
    if sys.platform == "win32":
        return ["explorer", f"/select,{path}"]
    if sys.platform == "darwin":
        return ["open", "-R", path]
    return None


def reveal_in_folder(path: str) -> bool:
    """Open the folder that contains ``path`` with the file selected (the folder itself
    if the file is gone).  False if nothing could be opened."""
    path = os.path.normpath(os.path.abspath(path))
    folder = os.path.dirname(path)
    if not os.path.isdir(folder):
        return False
    try:
        cmd = reveal_command(path) if os.path.isfile(path) else None
        if cmd:
            subprocess.Popen(cmd)                                # explorer returns 1 even on success
            return True
        if sys.platform == "win32":
            os.startfile(folder)                                 # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", folder])
        else:
            subprocess.Popen(["xdg-open", folder])
        return True
    except OSError:
        return False
