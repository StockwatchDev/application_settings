"""Utilities for file operations"""

import contextlib
import logging
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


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
            _copy_ownership(path, tmp)
            # after the ownership, as changing that can clear mode bits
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


def _copy_ownership(source: Path, target: Path) -> None:
    """Give target the owner and the group of source, as far as this is permitted."""
    if sys.platform == "win32":
        return  # windows has no owner and group that can be set like this
    status = source.stat()
    failed: list[str] = []
    # one by one: who may not give away a file may still be allowed to set its group
    try:
        shutil.chown(target, user=status.st_uid)
    except OSError:
        failed.append("owner")
    try:
        shutil.chown(target, group=status.st_gid)
    except OSError:
        failed.append("group")
    if failed:
        # not an error: the content is more important than keeping the ownership
        logger.warning("Saving %s changes its %s.", source, " and ".join(failed))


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
