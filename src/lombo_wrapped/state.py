"""The small JSON state file: which month was posted last. A missing or damaged file means "nothing posted yet"."""

import json
import os
from pathlib import Path


class StateError(Exception):
    """The state file could not be written."""


def last_posted(path: str) -> str | None:
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None
    value = data.get("last_posted") if isinstance(data, dict) else None
    return value if isinstance(value, str) else None


def save(path: str, month: str) -> None:
    """Write atomically (temporary name, then rename), so a crash never leaves half a file."""
    tmp = path + ".tmp"
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(tmp).write_text(json.dumps({"last_posted": month}))
        os.replace(tmp, path)
    except OSError as e:
        raise StateError(
            f"cannot write {path}: {e}. Mount a writable folder at /data or change LOMBO_WRAPPED_STATE_FILE."
        ) from e


def writable(path: str) -> bool:
    """True when the state file (or, before the first post, its folder) can be written."""
    p = Path(path)
    if p.exists():
        return p.is_file() and os.access(p, os.W_OK)
    folder = p.parent
    while not folder.exists():  # save() creates missing folders
        folder = folder.parent
    return folder.is_dir() and os.access(folder, os.W_OK)
