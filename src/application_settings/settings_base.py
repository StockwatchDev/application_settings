"""Module for handling settings."""

from dataclasses import KW_ONLY, fields, is_dataclass
from types import UnionType
from typing import Annotated, Any, Self, TypeVar, Union, cast, get_args, get_origin

from attributes_doc import attributes_doc
from pydantic import AliasChoices, ValidationError
from pydantic.dataclasses import dataclass, is_pydantic_dataclass
from pydantic_core import ArgsKwargs

from application_settings.container_base import ParameterContainerBase
from application_settings.container_section_base import ParameterContainerSectionBase
from application_settings.parameter_kind import ParameterKind
from application_settings.parametrization import ApplicationSettingsSection
from application_settings.protocols import UpdateableParameterContainerProtocol

from ._private.file_operations import FileFormat
from ._private.unknown_parameters import copy_tables, report_unknown_parameters

UpdateableParameterContainerT = TypeVar(
    "UpdateableParameterContainerT", bound=UpdateableParameterContainerProtocol
)


class SettingsSectionBase(ParameterContainerSectionBase):
    """Base class for SettingsSection classes, implements the abstract methods of the base(s)"""

    @staticmethod
    def kind() -> ParameterKind:
        """Return ParameterKind.SETTINGS"""
        return ParameterKind.SETTINGS


@attributes_doc
@dataclass(frozen=True)
class SettingsBase(ParameterContainerBase):
    """Base class for main Settings class, implements the abstract methods of the base(s)"""

    _: KW_ONLY
    application_settings: ApplicationSettingsSection = ApplicationSettingsSection()
    """Holds the settings parameters for application_settings"""

    @staticmethod
    def kind() -> ParameterKind:
        """Return ParameterKind.SETTINGS"""
        return ParameterKind.SETTINGS

    @staticmethod
    def default_file_format() -> FileFormat:
        """Return the default file format"""
        return FileFormat.JSON

    @classmethod
    def update(cls, changes: dict[str, Any]) -> Self:
        """Update the settings with data specified in changes and save.

        Parameters in changes that no class defines are ignored and logged as a warning.

        Raises:
            RuntimeError: if filepath() == None
        """
        return (
            _update_settings_section(  # pylint: disable=protected-access
                cls.get(), changes
            )
            ._set()
            ._save()
        )


def _update_settings_section(
    the_settings_container: UpdateableParameterContainerT,
    changes: dict[str, Any],
) -> UpdateableParameterContainerT:
    "Update parameters and sections with data specified in changes; sections are merged"
    return cast(UpdateableParameterContainerT, _merge(the_settings_container, changes))


def _merge(
    current: Any, change: Any, path: tuple[str, ...] = (), annotation: Any = None
) -> Any:
    """Return current with change merged into it; what change does not name is kept as is.

    annotation is the type of the field that holds current. If change is meant for another
    member of that union, then change is returned, for the holder of the field to validate.
    """
    if isinstance(current, dict) and isinstance(change, dict):
        args = [get_args(a) for a in _alternatives(annotation)]
        item = next((a[1] for a in args if len(a) == 2), None)
        return current | {
            key: (
                _merge(current[key], value, (*path, str(key)), item)
                if key in current
                else value
            )
            for key, value in change.items()
        }
    is_instance = is_dataclass(current) and not isinstance(current, type)
    if not isinstance(change, dict) or not is_instance:
        return change
    # not asdict(): that loses the class of nested instances and the aliases of fields
    values = {f.name: getattr(current, f.name) for f in fields(current) if f.init}
    cls: type[Any] = type(current)
    names = _names_by_alias(cls)
    fits_other = _fits_other_member(change, cls, annotation)
    if fits_other and not change.keys() <= _keys(cls):
        return change
    for key, value in cast(dict[str, Any], change).items():
        name = key if key in values else names.get(key, key)
        values[name] = (
            _merge(
                values[name],
                value,
                (*path, key),
                _annotation(cls, name),
            )
            if name in values
            else value
        )
    if not is_pydantic_dataclass(cls):
        return values  # validated as part of the pydantic dataclass that holds it
    try:
        instance = _validated_instance(cls, values)
    except ValidationError:
        if fits_other:  # e.g. change has the discriminator of that other member
            return change
        raise
    # never fatal: settings are lenient about unknown parameters, also in strict mode
    report_unknown_parameters(cls, values, False, path, change)
    return instance


def _annotation(cls: type[Any], name: str) -> Any:
    """The type of field name of a pydantic dataclass, or else None."""
    info = getattr(cls, "__pydantic_fields__", {}).get(name)
    return None if info is None else info.annotation


def _alternatives(annotation: Any) -> list[Any]:
    """The members of a union, or else the annotation itself; without Annotated."""
    if get_origin(annotation) is Annotated:
        return _alternatives(get_args(annotation)[0])
    # pylint: disable-next=consider-alternative-union-syntax
    if get_origin(annotation) in (Union, UnionType):
        return [a for arg in get_args(annotation) for a in _alternatives(arg)]
    return [annotation]


def _fits_other_member(change: dict[str, Any], cls: type[Any], annotation: Any) -> bool:
    """Whether another member of the union annotation defines everything change names."""
    return any(
        is_dataclass(other) and other is not cls and change.keys() <= _keys(other)
        for other in _alternatives(annotation)
    )


def _keys(cls: Any) -> set[str]:
    """The names and aliases of the fields of a dataclass."""
    return {f.name for f in fields(cls) if f.init} | set(_names_by_alias(cls))


def _names_by_alias(cls: type[Any]) -> dict[str, str]:
    """The field names of a pydantic dataclass by their aliases (not for an AliasPath)."""
    names: dict[str, str] = {}
    for name, info in getattr(cls, "__pydantic_fields__", {}).items():
        alias = info.validation_alias
        for choice in alias.choices if isinstance(alias, AliasChoices) else [alias]:
            if isinstance(choice, str):
                names[choice] = name
    return names


def _validated_instance(cls: type[Any], values: dict[str, Any]) -> Any:
    """Like cls(**values), but fields that have an alias can be given by their name."""
    instance: Any = object.__new__(cls)
    # what __init__ of a pydantic dataclass does, apart from by_name
    cls.__pydantic_validator__.validate_python(
        ArgsKwargs((), copy_tables(values)),
        self_instance=instance,
        by_name=True,
        by_alias=True,
    )
    return instance
