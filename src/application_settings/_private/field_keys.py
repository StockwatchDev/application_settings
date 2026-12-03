"""The keys under which the fields of parameter classes are found in data."""

import logging
from dataclasses import fields, is_dataclass
from typing import Any

from pydantic import AliasChoices, AliasPath

logger = logging.getLogger(__name__)

# the table that holds the name of a field, that name, and the path to which it is written
Rename = tuple[tuple[str, ...], str, list[str]]


def input_keys(cls: type[Any], name: str) -> list[str | AliasPath]:
    """The keys that validation reads for field name of a dataclass, in order of precedence."""
    if not (infos := getattr(cls, "__pydantic_fields__", None)):
        return [name]  # not a pydantic dataclass
    alias = infos[name].validation_alias
    config = getattr(cls, "__pydantic_config__", {})
    if alias is None or config.get("validate_by_alias") is False:
        return [name]
    keys: list[str | AliasPath] = (
        list(alias.choices) if isinstance(alias, AliasChoices) else [alias]
    )
    if config.get("validate_by_name") or config.get("populate_by_name"):
        keys.append(name)
    return keys


def find_value(cls: type[Any], name: str, data: dict[str, Any]) -> tuple[bool, Any]:
    """Whether data has a value for the field name of the pydantic dataclass cls, and that value."""
    for key in input_keys(cls, name):
        value: Any = data
        try:
            for part in key.path if isinstance(key, AliasPath) else [key]:
                value = value[part]
        except (KeyError, IndexError, TypeError):
            continue
        return True, value
    return False, None


def key_by_input_keys(
    instance: Any, data: Any, renames: list[Rename], path: tuple[str, ...] = ()
) -> Any:
    """Return data, which is asdict(instance), with the keys that loading it will read.

    renames is extended with the field names that are read as well, but are not written.
    """
    if is_dataclass(instance) and not isinstance(instance, type):
        cls = type(instance)
        keys = {fld.name: key_to_write(cls, fld.name) for fld in fields(instance)}
        used = {key[0] for key in keys.values()}  # a name can be the key of another one
        result: dict[str, Any] = {}
        for name, written in keys.items():
            if name not in used and name in input_keys(cls, name):
                renames.append((path, name, written))
            value = key_by_input_keys(
                getattr(instance, name), data[name], renames, (*path, *written)
            )
            *tables, key = written
            table = result
            for part in tables:
                table = table.setdefault(part, {})
            table[key] = value
        return result
    if isinstance(instance, dict):
        return {
            key: key_by_input_keys(item, value, renames, (*path, key))
            for item, (key, value) in zip(instance.values(), data.items())
        }
    if isinstance(instance, list | tuple):
        # an array in a file is replaced as a whole, so it has no names to rename
        return [
            key_by_input_keys(item, value, []) for item, value in zip(instance, data)
        ]
    return data


def rename_keys(data: dict[str, Any], renames: list[Rename]) -> None:
    """Move what data has under a field name to the key that is written; remove the name.

    What is under the written key already takes precedence. renames has to list a table
    before the names inside it.
    """
    for path, name, written in renames:
        if not isinstance(table := _get_table(data, path), dict) or name not in table:
            continue
        value = table.pop(name)
        *parents, key = written
        for part in parents:
            if not isinstance(table, dict):
                break
            table = table.setdefault(part, {})
        if isinstance(table, dict):
            table.setdefault(key, value)


def _get_table(data: Any, path: tuple[str, ...]) -> Any:
    for part in path:
        if not isinstance(data, dict):
            return None
        data = data.get(part)
    return data


def key_to_write(cls: type[Any], name: str) -> list[str]:
    """The path of the first key that validation reads and that can be written."""
    # the first one: a key of lower precedence would lose from one that is in the file
    for key in input_keys(cls, name):
        path = key.path if isinstance(key, AliasPath) else [key]
        if all(isinstance(part, str) for part in path):
            return [str(part) for part in path]
    # shortcut: an AliasPath with an index is not written back, build lists if ever needed
    logger.warning(
        "Parameter %s of %s cannot be saved such that it is read again.",
        name,
        cls.__name__,
    )
    return [name]
