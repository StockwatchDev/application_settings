"""Functions for storing dicts to and loading dicts from toml files."""

# pylint: disable=duplicate-code

import logging
from pathlib import Path
from typing import Any

import tomlkit

from application_settings._private.file_operations_utils import (
    deep_update,
    write_atomically,
)

logger = logging.getLogger(__name__)


def load_toml(path: Path) -> dict[str, Any]:
    """Load the info in the toml file given by path and return as dict"""
    data_stored: dict[str, Any] = {}
    if (
        path.stat().st_size > 0
    ):  # this evaluates to false if the file does not exist or is empty
        with path.open(mode="r", encoding="utf-8") as fptr:
            data_stored = tomlkit.load(fptr).unwrap()
    else:
        logger.warning("File %s does not exist or is empty.", path)
    return data_stored


def save_toml(path: Path, data: dict[str, Any]) -> None:
    """Update the toml file given by path with data"""
    old_data = load_toml(path)
    updated_data = deep_update(old_data, data)
    write_atomically(path, tomlkit.dumps(updated_data))
