"""Functions for storing dicts to and loading dicts from toml files."""

# pylint: disable=duplicate-code

import logging
from pathlib import Path
from typing import Any

import tomlkit

from application_settings._private.field_keys import Rename, rename_keys
from application_settings._private.file_operations_utils import (
    deep_update,
    write_atomically,
)

logger = logging.getLogger(__name__)


def load_toml(path: Path) -> dict[str, Any]:
    """Load the info in the toml file given by path and return as dict"""
    if text := (path.read_text(encoding="utf-8") if path.is_file() else ""):
        return tomlkit.parse(text).unwrap()
    logger.warning("File %s does not exist or is empty.", path)
    return {}


def save_toml(
    path: Path, data: dict[str, Any], renames: list[Rename] | None = None
) -> None:
    """Update the toml file given by path with data"""
    old_data = load_toml(path)
    rename_keys(old_data, renames or [])
    updated_data = deep_update(old_data, data)
    write_atomically(path, tomlkit.dumps(updated_data))
