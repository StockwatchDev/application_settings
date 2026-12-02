"""Functions for storing dicts to and loading dicts from file."""

import logging
from collections.abc import Callable
from enum import Enum, unique
from pathlib import Path
from typing import Any, cast

from pathvalidate import is_valid_filepath

from application_settings._private.field_keys import Rename
from application_settings._private.file_operations_utils import deep_update
from application_settings._private.json_file_operations import load_json, save_json
from application_settings._private.toml_file_operations import load_toml, save_toml
from application_settings.parameter_kind import ParameterKind

logger = logging.getLogger(__name__)


@unique
class FileFormat(Enum):
    """File formats that are supported by application_settings"""

    TOML = "toml"
    JSON = "json"


def _check_filepath(
    path: Path | None,
    throw_if_invalid_path: bool,
    throw_if_file_not_found: bool,
    create_file_if_not_found: bool,
) -> bool:
    """Log an error and/or throw if path cannot be loaded and return a bool whether it can"""
    if not path:
        err_mess = f"Path {str(path)} not valid."
        if throw_if_invalid_path:
            raise FileNotFoundError(err_mess)
        logger.error(err_mess)
        return False
    ext = path.suffix[1:].lower()
    try:
        FileFormat(ext)
    except ValueError:
        logger.error("Unknown file format %s given in %s.", ext, path)
        return False
    if not path.is_file():
        mess = f"Path {str(path)} is not a file."
        if create_file_if_not_found:
            path.touch()
            if not path.is_file():
                logger.error("Creation of file %s failed.", str(path))
                return False
            logger.info("File %s created.", str(path))
            return True
        if throw_if_file_not_found:
            raise FileNotFoundError(mess)
        logger.warning(mess)
        return False
    return True


def _container_class_keys(kind: ParameterKind) -> tuple[str, str]:
    kind_str = kind.value.lower()
    return f"application_{kind_str}", f"{kind_str}_container_class"


def get_container_from_file(
    kind: ParameterKind, path: Path | None, throw_if_file_not_found: bool
) -> str:
    """Load data from the file given in path; log error or throw if not possible"""
    if not _check_filepath(
        path,
        throw_if_invalid_path=throw_if_file_not_found,
        throw_if_file_not_found=throw_if_file_not_found,
        create_file_if_not_found=False,
    ):
        # _check_filepath has already logged why (or raised, if throw_if_file_not_found)
        return ""
    real_path = cast(Path, path)
    if not (loader := _get_loader(path=real_path)):
        logger.warning(
            "Unknown file format %s given in %s.",
            real_path.suffix[1:].lower(),
            real_path,
        )
        return ""

    the_keys = _container_class_keys(kind)
    if not (appl_sec := cast(dict[str, Any], loader(real_path).get(the_keys[0], {}))):
        logger.warning(
            "File %s does not contain a section %s.", str(real_path), the_keys[0]
        )
        return ""

    if not (container_class := cast(str, appl_sec.get(the_keys[1], ""))):
        logger.warning(
            "File %s does not contain a key %s in section %s.",
            str(real_path),
            the_keys[1],
            the_keys[0],
        )
        return ""

    return container_class


def load(
    kind: ParameterKind, path: Path | None, throw_if_file_not_found: bool
) -> dict[str, Any]:
    """Load data from the file given in path; log error or throw if not possible"""
    if _check_filepath(
        path,
        throw_if_invalid_path=throw_if_file_not_found,
        throw_if_file_not_found=throw_if_file_not_found,
        create_file_if_not_found=False,
    ):
        real_path = cast(Path, path)
        if loader := _get_loader(path=real_path):
            if kind == ParameterKind.CONFIG:
                return _load_with_includes(real_path, throw_if_file_not_found, loader)
            return loader(real_path)
    logger.warning(
        "Trying with default values, as loading from file is impossible. This may fail."
    )
    return {}


def save(path: Path, data: dict[str, Any], renames: list[Rename] | None = None) -> None:
    """Save data to the file given in path; log error or throw if not possible"""
    if _check_filepath(
        path,
        throw_if_invalid_path=True,
        throw_if_file_not_found=False,
        create_file_if_not_found=True,
    ):
        if saver := _get_saver(path=path):
            return saver(path, data, renames)
    return None


def _get_loader(path: Path) -> Callable[[Path], dict[str, Any]] | None:
    """Return the loader to be used for the file extension ext and the kind (Config or Settings)"""
    # TODO: enable with_includes for all all kinds
    ext = path.suffix[1:].lower()
    if ext == FileFormat.JSON.value:
        return load_json
    if ext == FileFormat.TOML.value:
        return load_toml
    return None


def _load_with_includes(
    path: Path,
    throw_if_file_not_found: bool,
    loader: Callable[[Path], dict[str, Any]],
    chain: tuple[Path, ...] = (),
) -> dict[str, Any]:
    """Load a file and, recursively, the files it includes; chain holds the files being loaded."""
    # the target of a symlink only serves to recognise a file: extension and folder are
    # those of the link
    chain = (*chain, path.resolve())
    if chain[-1] in chain[:-1]:
        raise ValueError(
            "The include chain is circular: " + " -> ".join(str(p) for p in chain)
        )
    data_stored = loader(path)
    # later includes win over earlier ones, and the including file wins over all
    data_included: dict[str, Any] = {}
    for included_file in _included_files(data_stored):
        # includes are loaded before references are resolved, so they cannot hold one
        if "${" in included_file:
            raise ValueError(
                "__include__ does not support references, so '${' is not allowed "
                f"in a path; use a literal path instead of '{included_file}'"
            )
        if is_valid_filepath(included_file, platform="auto"):
            included_file_path = Path(included_file)
            if not included_file_path.is_absolute():
                included_file_path = path.parents[0] / included_file_path
            # resolve the folder only: this removes '..', and a symlink keeps its name
            included_file_path = (
                included_file_path.parent.resolve() / included_file_path.name
            )
            if _check_filepath(
                included_file_path,
                throw_if_invalid_path=throw_if_file_not_found,
                throw_if_file_not_found=throw_if_file_not_found,
                create_file_if_not_found=False,
            ):
                # _check_filepath accepted the extension, so there is a loader for it
                included_loader = cast(
                    Callable[[Path], dict[str, Any]], _get_loader(included_file_path)
                )
                data_included = deep_update(
                    data_included,
                    _load_with_includes(
                        included_file_path,
                        throw_if_file_not_found,
                        included_loader,
                        chain,
                    ),
                )
        else:
            raise ValueError(
                f"Given path: '{included_file}' is not a valid path for this OS"
            )
    data_own = {
        key: value for key, value in data_stored.items() if key != "__include__"
    }
    return deep_update(data_included, data_own)


def _included_files(data: dict[str, Any]) -> list[str]:
    """Return the paths in __include__; raise a ValueError if it is not a path or a list of paths."""
    if "__include__" not in data:
        return []
    value = data["__include__"]
    paths = value if isinstance(value, list) else [value]
    if not all(isinstance(item, str) and item for item in paths):
        raise ValueError(
            f"__include__ must be a path or a list of paths, got {value!r}"
        )
    return cast(list[str], paths)


def _get_saver(path: Path) -> Callable[..., None] | None:
    """Return the loader to be used for the file extension ext and the kind (Config or Settings)"""
    # TODO: enable with_includes for all kinds
    ext = path.suffix[1:].lower()
    if ext == FileFormat.JSON.value:
        return save_json
    if ext == FileFormat.TOML.value:
        return save_toml
    return None
