"""Functions for storing dicts to and loading dicts from json files."""

# pylint: disable=duplicate-code

import json
import logging
from pathlib import Path
from typing import Any

from application_settings._private.file_operations_utils import (
    deep_update,
    write_atomically,
)

logger = logging.getLogger(__name__)


def load_json(path: Path) -> dict[str, Any]:
    """Load the info in the json file given by path and return as dict"""
    data_stored: dict[str, Any] = {}
    if (
        path.stat().st_size > 0
    ):  # this evaluates to false if the file does not exist or is empty
        with path.open(mode="r", encoding="utf-8") as fptr:
            data_stored = json.load(fptr)
    else:
        logger.warning("File %s does not exist or is empty.", path)
    return data_stored


def save_json(path: Path, data: dict[str, Any]) -> None:
    """Update the json file given by path with the data"""
    old_data = load_json(path)
    updated_data = deep_update(old_data, data)
    write_atomically(path, json.dumps(updated_data, indent=2, ensure_ascii=False))
