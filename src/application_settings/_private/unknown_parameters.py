"""Find and report parameters in data that the parameter classes do not define."""

import logging
from collections.abc import Container
from typing import Any

from pydantic import TypeAdapter, ValidationError
from pydantic_core import ArgsKwargs, ErrorDetails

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


def _contains(node: Any, key: int | str) -> bool:
    """Whether key is a key of the table, or an index of the array, node."""
    if isinstance(node, dict):
        return key in node
    return isinstance(node, list | tuple) and isinstance(key, int) and key < len(node)


def _unknown_first(errors: list[ErrorDetails]) -> tuple[bool, bool, int]:
    """Sort key for the errors of the members of a union: the best match comes first."""
    unknown = sum(item["type"] in _UNKNOWN_ERROR_TYPES for item in errors)
    # a member without unknown keys must not hide those of the others
    return not unknown, unknown < len(errors), unknown


def _of_best_members(
    errors: list[ErrorDetails], node: Any, depth: int = 0
) -> list[ErrorDetails]:
    """Drop the errors of the union members that match node, found at depth, less well.

    Every member of a union reports its errors, so a key that is valid for one member is
    unknown to another. The location of such an error has the name of the member, which
    is not a key in the data, followed by the location within the same table.
    """
    kept: list[ErrorDetails] = []
    groups: dict[int | str, list[ErrorDetails]] = {}
    for item in errors:
        if len(item["loc"]) > depth:
            groups.setdefault(item["loc"][depth], []).append(item)
        else:
            kept.append(item)
    members: list[list[ErrorDetails]] = []
    for part, group in groups.items():
        if _contains(node, part):
            kept += _of_best_members(group, node[part], depth + 1)
        elif any(
            len(item["loc"]) > depth + 1 and _contains(node, item["loc"][depth + 1])
            for item in group
        ):
            members.append(_of_best_members(group, node, depth + 1))
        else:
            kept += group
    if members:
        # shortcut: the member with the fewest unknown keys, which need not be the one
        # that pydantic takes with union_mode="left_to_right"; only the names differ
        best = min(members, key=_unknown_first)  # in one line mypy infers a wrong type
        kept += best
    return kept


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
        errors = error.errors(
            include_input=False, include_url=False, include_context=False
        )
        for item in _of_best_members(errors, data):
            path = ".".join(str(part) for part in (*parent, *item["loc"]))
            if item["type"] not in _UNKNOWN_ERROR_TYPES:
                failed.append(path or "the root")
            elif item["loc"] != ("$schema",):  # used by editors in json files
                if changed is None or item["loc"][0] in changed:
                    unknown.append(path)
        # a union also has other errors next to the unknown ones; without any unknown
        # one, a validator failed that passed before and may hide an unknown parameter
        return unknown, [] if unknown else failed
    # pydantic passes on what is not a ValueError or an AssertionError of a validator
    except Exception:  # pylint: disable=broad-exception-caught
        # the data was valid a moment ago, so the check must not make loading crash
        return [], [".".join(parent) or "the root"]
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
