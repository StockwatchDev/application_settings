"""Find and report parameters in data that the parameter classes do not define."""

import logging
from collections.abc import Container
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


def _find_unknown_parameters(
    cls: type[Any],
    data: dict[str, Any],
    parent: tuple[str, ...],
    changed: Container[str] | None,
) -> tuple[list[str], list[str]]:
    """Return the dotted paths of the unknown parameters in data, which must be valid for cls.

    The second list is only filled if the check failed: it then has the paths at which
    the second validation failed for another reason.
    """
    try:
        TypeAdapter(cls).validate_python(
            ArgsKwargs((), copy_tables(data)),  # what cls(**data) hands to pydantic
            strict=False,  # a class with ConfigDict(strict=True) would only accept instances
            extra="forbid",
            # the data of update() holds the current values by the names of the fields
            by_name=None if changed is None else True,
        )
    except ValidationError as error:
        unknown: list[str] = []
        failed: list[str] = []
        for item in error.errors(
            include_input=False, include_url=False, include_context=False
        ):
            path = ".".join(str(part) for part in (*parent, *item["loc"]))
            if item["type"] not in _UNKNOWN_ERROR_TYPES:
                failed.append(path or "the root")
            elif item["loc"] != ("$schema",):  # used by editors in json files
                if changed is None or item["loc"][0] in changed:
                    unknown.append(path)
        # a union also has other errors next to the unknown ones; without any unknown
        # one, a validator failed that passed before and may hide an unknown parameter
        return unknown, [] if unknown else failed
    return [], []


def report_unknown_parameters(
    cls: type[Any],
    data: dict[str, Any],
    is_fatal: bool,
    parent: tuple[str, ...] = (),
    changed: Container[str] | None = None,
) -> None:
    """Log the unknown parameters in data as warnings; if is_fatal, log errors and raise.

    A check that cannot be done is treated in the same way. parent is the path of data
    in the container. With changed, data holds the current values with changes merged
    into them; only the unknown parameters among the keys in changed are reported.

    Raises:
        UnknownParameterError: if is_fatal and data has unknown parameters or cannot
            be checked for them
    """
    paths, failed = _find_unknown_parameters(cls, data, parent, changed)
    if paths:
        messages = [f"Unknown parameter {path}." for path in paths]
        summary = f"Unknown parameter(s): {', '.join(paths)}"
    elif failed:
        # names only: the messages of validators may show values
        summary = (
            "Unknown parameters cannot be checked, because validating a second time "
            f"fails for: {', '.join(failed)}"
        )
        messages = [summary]
    else:
        return
    for message in messages:
        logger.log(logging.ERROR if is_fatal else logging.WARNING, message)
    if is_fatal:
        raise UnknownParameterError(summary)
