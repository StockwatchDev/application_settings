"""Functions for storing dicts to and loading dicts from json files."""

# pylint: disable=duplicate-code

import json
import logging
from pathlib import Path
from typing import Any, cast

from application_settings._private.field_keys import Rename, rename_keys
from application_settings._private.file_operations_utils import (
    deep_update,
    write_atomically,
)

logger = logging.getLogger(__name__)


def load_json(path: Path) -> dict[str, Any]:
    """Load the info in the json file given by path and return as dict"""
    if text := (path.read_text(encoding="utf-8") if path.is_file() else ""):
        return cast(dict[str, Any], json.loads(text))
    logger.warning("File %s does not exist or is empty.", path)
    return {}


def save_json(
    path: Path, data: dict[str, Any], renames: list[Rename] | None = None
) -> None:
    """Update the json file given by path with the data"""
    old_data = load_json(path)
    rename_keys(old_data, renames or [])
    updated_data = deep_update(old_data, data)
    text = json.dumps(updated_data, indent=2, ensure_ascii=False)
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        # a lone surrogate, as in a file name that is not UTF-8, can only be escaped
        text = json.dumps(updated_data, indent=2)
    write_atomically(path, text)
