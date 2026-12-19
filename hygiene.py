"""Check project files without following symbolic links."""
import os
import stat
import sys


def classify(name, mode, root=False, data=None):
    if stat.S_ISLNK(mode):
        return "error"
    if stat.S_ISDIR(mode):
        if name == "__pycache__":
            return "error"
        return "skip" if root and name == ".git" else "directory"
    if not stat.S_ISREG(mode) or data is None or b"\0" in data:
        return "error"
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return "error"
    return "file"


def check_tree(path):
    try:
        with os.scandir(path) as entries:
            for entry in entries:
                mode = entry.stat(follow_symlinks=False).st_mode
                kind = classify(entry.name, mode, path == ".")
                if kind == "error" and stat.S_ISREG(mode):
                    with open(entry.path, "rb") as source:
                        kind = classify(entry.name, mode, path == ".", source.read())
                if kind == "error":
                    return False
                if kind == "directory" and not check_tree(entry.path):
                    return False
    except OSError:
        return False
    return True


if __name__ == "__main__":
    if not check_tree("."):
        print("Project hygiene check failed", file=sys.stderr)
        sys.exit(1)
