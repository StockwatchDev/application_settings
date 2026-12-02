"""Utilities for file operations"""

import contextlib
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any


def write_atomically(path: Path, text: str) -> None:
    """Write text to path as UTF-8, such that path holds either the old or the new text."""
    path = path.resolve()  # replace the target of a symlink, not the symlink itself
    if path.exists():
        # raises for a read-only file: posix would replace it nevertheless, and windows
        # would fail only after a temporary file is made that it then cannot remove
        with path.open("ab"):
            pass
    tmp: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as fptr:
            tmp = Path(fptr.name)
            fptr.write(text)
            fptr.flush()
            os.fsync(fptr.fileno())  # pathlib has no fsync
        if path.exists():
            shutil.copymode(path, tmp)  # the temporary file is created as 0o600
        # on Windows, a virus scanner can hold the file for a moment after it is written
        for delay in (0.01, 0.02, 0.04, 0.08):
            try:
                tmp.replace(path)
                return
            except PermissionError:
                time.sleep(delay)
        tmp.replace(path)
    except BaseException:
        if tmp:
            with contextlib.suppress(OSError):
                tmp.unlink()
        raise


def deep_update(
    mapping: dict[str, Any], *updating_mappings: dict[str, Any]
) -> dict[str, Any]:
    """Update a nested dictionary or similar mapping."""
    updated_mapping = mapping.copy()
    for updating_mapping in updating_mappings:
        for k, v in updating_mapping.items():
            if (
                k in updated_mapping
                and isinstance(updated_mapping[k], dict)
                and isinstance(v, dict)
            ):
                updated_mapping[k] = deep_update(updated_mapping[k], v)
            else:
                updated_mapping[k] = v
    return updated_mapping
