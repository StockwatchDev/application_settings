"""Module for handling settings."""

from dataclasses import KW_ONLY, fields, is_dataclass
from typing import Any, Self, TypeVar, cast

from attributes_doc import attributes_doc
from pydantic import AliasChoices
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


def _merge(current: Any, change: Any, path: tuple[str, ...] = ()) -> Any:
    """Return current with change merged into it; what change does not name is kept as is."""
    if not isinstance(change, dict):
        return change
    if isinstance(current, dict):
        return current | {
            key: (
                _merge(current[key], value, (*path, str(key)))
                if key in current
                else value
            )
            for key, value in change.items()
        }
    if not is_dataclass(current) or isinstance(current, type):
        return change
    # not asdict(): that loses the class of nested instances and the aliases of fields
    values = {f.name: getattr(current, f.name) for f in fields(current) if f.init}
    names = _names_by_alias(type(current))
    for key, value in cast(dict[str, Any], change).items():
        name = key if key in values else names.get(key, key)
        values[name] = (
            _merge(values[name], value, (*path, key)) if name in values else value
        )
    if not is_pydantic_dataclass(type(current)):
        return values  # validated as part of the pydantic dataclass that holds it
    instance = _validated_instance(type(current), values)
    # never fatal: settings are lenient about unknown parameters, also in strict mode
    report_unknown_parameters(type(current), values, False, path, change)
    return instance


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
