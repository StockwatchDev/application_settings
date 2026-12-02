"""Abstract base class for sections to be added to containers and container sections for configuration and settings."""

import logging
from abc import ABC, abstractmethod
from dataclasses import fields
from typing import Any, Self, cast

from pydantic import AliasChoices, AliasPath, ValidationError
from pydantic.dataclasses import is_pydantic_dataclass

from application_settings._private.secret_checks import (
    forbid_secrets,
    redact_validation_error,
)
from application_settings._private.unknown_parameters import (
    copy_tables,
    report_unknown_parameters,
)
from application_settings.parameter_kind import ParameterKind, ParameterKindStr
from application_settings.parametrization import log_level
from application_settings.protocols import ParameterContainerSectionProtocol

logger = logging.getLogger(__name__)


class ParameterContainerSectionBase(ABC):
    """Base class for all ParameterContainerSection classes"""

    @staticmethod
    @abstractmethod
    def kind() -> ParameterKind:
        """Return either ParameterKind.CONFIG or ParameterKind.SETTINGS"""
        # method defined here because it is called by cls.kind_string()

    @classmethod
    def kind_string(cls) -> ParameterKindStr:
        """Return either 'Config' or 'Settings'"""
        return cls.kind().value

    @classmethod
    def get(cls) -> Self:
        """Get the singleton; if not existing, create it. Loading from file only done for a container."""

        if (_the_container_or_none := cls._get()) is None:
            # no config section has been made yet
            cls.get_without_load()
            # so let's instantiate one and keep it in the global store
            return cls._create_instance()
        return _the_container_or_none

    @classmethod
    def get_without_load(cls) -> None:
        """Get has been called on a section before a load was done; handle this."""
        # get() is called on a Section but the application
        # has not yet created or loaded a config.
        logger.log(
            log_level(cls.kind()),
            "%s section %s accessed before data has been loaded; "
            "will try to load via command line parameter '--%s_file'",
            cls.kind_string(),
            cls.__name__,
            cls.__name__,
        )

    @classmethod
    def set(cls, data: dict[str, Any]) -> Self:
        """Create a new dataclass instance using data and set the singleton.

        Raises:
            UnknownParameterError: if data for a config has unknown parameters and the
                stored ApplicationConfigSection says to apply strict mode
            ValidationError: if a value cannot be coerced into the specified parameter type
        """
        new_instance = cls._build(data)
        new_instance._report_deviations(data, log_level(cls.kind()) == logging.WARNING)
        return new_instance._set()

    @classmethod
    def _build(cls, data: dict[str, Any]) -> Self:
        """Create a new dataclass instance using data, without setting the singleton."""
        try:
            return cls(**copy_tables(data))
        except ValidationError as error:
            if (redacted := redact_validation_error(error, cls)) is error:
                raise
            raise redacted from None  # the original error shows the secrets

    def _report_deviations(self, data: dict[str, Any], is_strict: bool) -> None:
        """Report defaults and unknown parameters; unknown ones are fatal for a strict config."""
        # config sections may be initialized without data in two situations:
        # - during import, because a config section is a class variables of
        #   a dataclass and hence will always be initialized without data if
        #   they has a default value;
        # - when the application is used in a zero conf manner.
        # In these cases we don't want to do check for uninitialized and we
        # will not have extra parameters, in all other cases we do check.
        if not data:
            return
        level = logging.WARNING if is_strict else logging.DEBUG
        self._report_defaults(data, level)
        # a class without the dataclass decorator is rejected in _set()
        if is_pydantic_dataclass(type(self)):
            report_unknown_parameters(
                type(self),
                data,
                level,
                is_strict and self.kind() == ParameterKind.CONFIG,
            )

    @classmethod
    def _get(
        cls,
    ) -> Self | None:
        """Get the singleton."""
        if the_container := _ALL_CONTAINER_SECTION_SINGLETONS.get(id(cls)):
            return cast(Self, the_container)
        return None

    @classmethod
    def _create_instance(
        cls, throw_if_file_not_found: bool = False  # pylint: disable=unused-argument
    ) -> Self:
        """Create a new ParameterContainerSection with default values. May go wrong if section is not zeroconf."""
        return cls.set({})

    def _set(self) -> Self:
        """Store the singleton."""
        _check_dataclass_decorator(self)
        if self.kind() == ParameterKind.SETTINGS:
            forbid_secrets(self)
        _ALL_CONTAINER_SECTION_SINGLETONS[id(self.__class__)] = self
        subsections = [
            attr
            for attr in vars(self).values()
            if isinstance(attr, ParameterContainerSectionProtocol)
        ]
        for subsec in subsections:
            subsec._set()  # pylint: disable=protected-access
        return self

    @staticmethod
    def _is_parameter_container_section(a_field_type: Any) -> bool:
        try:
            return issubclass(a_field_type, ParameterContainerSectionProtocol)
        except TypeError:
            return False

    def _report_defaults(
        self, data: dict[str, Any], level: int, section_name: str = ""
    ) -> Self:
        """Log the parameters that are not present in data."""

        # Subclasses shall be pydantic dataclasses, however, this base class is not
        # Hence, filter in order to do this check only for instances of pydantic dataclasses.
        if is_pydantic_dataclass(type(self)):
            # log message needs to specify the section and the root section has no section_name
            section_specifier = (
                f" in section {section_name}"
                if section_name
                else " in the root section"
            )
            # get the names of all fields
            field_names = {fld.name for fld in fields(self)}  # type: ignore[arg-type]
            # get the names of all fields that are a subsection
            subsection_names = {
                fld.name
                for fld in fields(self)  # type: ignore[arg-type]
                if self._is_parameter_container_section(fld.type)
            }
            # the values that data has for the fields, by field name
            given = {
                name: value
                for name in field_names
                for found, value in (_find_value(type(self), name, data),)
                if found
            }
            # uninitialized fields are found by removing from field_names the subsection_names
            # and the fields that are set in data
            for uninitialized_field in field_names - subsection_names - set(given):
                logger.log(
                    level,
                    "Parameter %s%s initialized with default value.",
                    uninitialized_field,
                    section_specifier,
                )
            # names of subsections should be prefixed with the current section_name, followed by a dot
            prefix = f"{section_name}." if section_name else ""
            # recurse into subsections, if any
            for subsec_name in subsection_names:
                # a value that is not a table, such as an instance, has no defaults to report
                if isinstance(sub_data := given.get(subsec_name, {}), dict):
                    subsec = cast(
                        ParameterContainerSectionProtocol, getattr(self, subsec_name)
                    )
                    subsec._report_defaults(  # pylint: disable=protected-access
                        sub_data, level, f"{prefix}{subsec_name}"
                    )
        return self


def _find_value(cls: type[Any], name: str, data: dict[str, Any]) -> tuple[bool, Any]:
    """Whether data has a value for the field name of the pydantic dataclass cls, and that value."""
    alias = cls.__pydantic_fields__[name].validation_alias
    keys: list[str | AliasPath] = []
    if isinstance(alias, AliasChoices):
        keys.extend(alias.choices)
    elif alias is not None:
        keys.append(alias)
    config = getattr(cls, "__pydantic_config__", {})
    if (
        alias is None
        or config.get("validate_by_name")
        or config.get("populate_by_name")
    ):
        keys.append(name)
    for key in keys:
        value: Any = data
        try:
            for part in key.path if isinstance(key, AliasPath) else [key]:
                value = value[part]
        except (KeyError, IndexError, TypeError):
            continue
        return True, value
    return False, None


def _check_dataclass_decorator(obj: Any) -> None:
    # TODO: check if we can do this in a static analysis rather than runtime
    if not (is_pydantic_dataclass(type(obj))):
        raise TypeError(
            f"{obj} is not a pydantic dataclass instance; did you forget to add "
            f"'@dataclass(frozen=True)' when you defined {obj.__class__}?"
        )
    # We don't have to test for frozen=True, because a TypeError will be raised
    # by dataclass anyway if the subclass is not frozen


_ALL_CONTAINER_SECTION_SINGLETONS: dict[int, ParameterContainerSectionProtocol] = {}
