"""Find and report parameters in data that the parameter classes do not define."""

import logging
from typing import Any

from pydantic import TypeAdapter, ValidationError
from pydantic_core import ArgsKwargs

logger = logging.getLogger(__name__)

_UNKNOWN_ERROR_TYPES = ("extra_forbidden", "unexpected_keyword_argument")


class UnknownParameterError(ValueError):
    """Raised in strict mode when a config has parameters that no class defines"""


def copy_tables(value: Any) -> Any:
    """Copy the tables and arrays, so that a 'before' validator cannot change the original data."""
    # no deepcopy: values passed to set() need not be copyable, e.g. a stream
    if isinstance(value, dict):
        return {key: copy_tables(item) for key, item in value.items()}
    if isinstance(value, list):
        return [copy_tables(item) for item in value]
    return value


def _find_unknown_parameters(cls: type[Any], data: dict[str, Any]) -> list[str]:
    """Return the dotted paths of the unknown parameters in data, which must be valid for cls."""
    try:
        TypeAdapter(cls).validate_python(
            ArgsKwargs((), copy_tables(data)),  # what cls(**data) hands to pydantic
            strict=False,  # a class with ConfigDict(strict=True) would only accept instances
            extra="forbid",
        )
    except ValidationError as error:
        return [
            ".".join(str(part) for part in item["loc"])
            for item in error.errors(
                include_input=False, include_url=False, include_context=False
            )
            if item["type"] in _UNKNOWN_ERROR_TYPES
            and item["loc"] != ("$schema",)  # used by editors in json files
        ]
    return []


def report_unknown_parameters(
    cls: type[Any], data: dict[str, Any], is_fatal: bool
) -> None:
    """Log the unknown parameters in data as warnings; if is_fatal, log errors and raise.

    Raises:
        UnknownParameterError: if is_fatal and data has unknown parameters
    """
    if not (paths := _find_unknown_parameters(cls, data)):
        return
    for path in paths:
        logger.log(
            logging.ERROR if is_fatal else logging.WARNING,
            "Unknown parameter %s.",
            path,
        )
    if is_fatal:
        raise UnknownParameterError(f"Unknown parameter(s): {', '.join(paths)}")
