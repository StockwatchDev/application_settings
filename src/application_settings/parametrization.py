"""Defines parameters for application_settings"""

# pylint: disable=duplicate-code

import logging
from abc import ABC, abstractmethod
from dataclasses import fields
from typing import Any, Self, cast

from attributes_doc import attributes_doc
from pydantic.dataclasses import dataclass, is_pydantic_dataclass

from application_settings._private.field_keys import find_value
from application_settings._private.unknown_parameters import report_unknown_parameters
from application_settings.parameter_kind import ParameterKind, ParameterKindStr
from application_settings.protocols import ParameterContainerSectionProtocol

logger = logging.getLogger(__name__)


# This is not an example how to implement a ConfigSection
# because class ApplicationSettingsContainerSectionBase (re-)implements all methods of ContainerSectionBase.
# This is done so that this class will meet the ParameterContainerSection protocol
# yet does not inherit from ContainerSectionBase and therewith prevents circular imports.


def log_level(kind: ParameterKind) -> int:
    """Return the log level taking into consideration whether or not strict_mode is applied"""
    if kind == ParameterKind.CONFIG:
        return (
            logging.WARNING
            if ApplicationConfigSection.get().strict_mode
            else logging.DEBUG
        )
    if kind == ParameterKind.SETTINGS:
        return (
            logging.WARNING
            if ApplicationSettingsSection.get().strict_mode
            else logging.DEBUG
        )
    raise ValueError(f"Unknown value {kind} for ParameterKind.")


class ApplicationSettingsContainerSectionBase(ABC):
    """Behavior for parametrization of the application_settings library package"""

    @staticmethod
    @abstractmethod
    def kind() -> ParameterKind:
        """Return either ParameterKind.CONFIG or ParameterKind.SETTINGS"""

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
        # Don't do anything here

    @classmethod
    def set(cls, data: dict[str, Any]) -> Self:
        """Create a new dataclass instance using data and set the singleton.

        Raises:
            UnknownParameterError: if data for the config section has unknown parameters
                and says to apply strict mode
        """
        new_instance = cls(**data)
        # config sections may be initialized without data in two situations:
        # - during import, because a config section is a class variables of
        #   a dataclass and hence will always be initialized without data if
        #   they has a default value;
        # - when the application is used in a zero conf manner.
        # In these cases we don't want to do check for uninitialized and we
        # will not have extra parameters, in all other cases we do check.
        if data:
            is_strict = bool(getattr(new_instance, "strict_mode", False))
            level = logging.WARNING if is_strict else logging.DEBUG
            new_instance._report_defaults(data, level)
            report_unknown_parameters(
                cls, data, is_strict and cls.kind() == ParameterKind.CONFIG
            )
        return new_instance._set()

    @classmethod
    def _get(
        cls,
    ) -> Self | None:
        """Get the singleton."""
        if the_container := _ALL_APPLICATION_SETTINGS_CONTAINER_SECTION_SINGLETONS.get(
            id(cls)
        ):
            return cast(Self, the_container)
        return None

    @classmethod
    def _create_instance(
        cls, throw_if_file_not_found: bool = False  # pylint: disable=unused-argument
    ) -> Self:
        """Create a new ContainerSection with default values. Likely that this is wrong."""
        return cls.set({})

    def _set(self) -> Self:
        """Store the singleton."""
        # no need to do the check on dataclass decorator
        # also for the base classes: log_level() has to find the section of an
        # application that declares a subclass of ApplicationConfigSection
        for cls in type(self).__mro__:
            if (
                issubclass(cls, ApplicationSettingsContainerSectionBase)
                and cls is not ApplicationSettingsContainerSectionBase
            ):
                _ALL_APPLICATION_SETTINGS_CONTAINER_SECTION_SINGLETONS[id(cls)] = self
        # ApplicationSettingsSection does not have subsections
        return self

    def _report_defaults(
        self, data: dict[str, Any], level: int, section_name: str = ""
    ) -> Self:
        """Log the parameters that are not present in data."""

        # Subclasses shall be pydantic dataclasses, however, this base class is not
        # Hence, filter in order to do this check only for instances of pydantic dataclasses.
        if is_pydantic_dataclass(type(self)):
            # log message needs to specify the section and the root section has no section_name
            section_specifier = f" in section {section_name}"
            # get the names of all fields
            field_names = {fld.name for fld in fields(self)}  # type: ignore[arg-type]
            # there are no subsections here
            # the fields for which data has no value, whatever key it is read from
            given = {n for n in field_names if find_value(type(self), n, data)[0]}
            for uninitialized_field in field_names - given:
                logger.log(
                    level,
                    "Parameter %s%s initialized with default value.",
                    uninitialized_field,
                    section_specifier,
                )
        return self


@attributes_doc
@dataclass(frozen=True)
class ApplicationSettingsSection(ApplicationSettingsContainerSectionBase):
    """Settings parameters for the application_settings library package"""

    settings_container_class: str = "application_settings.SettingsBase"
    """Class that defines the root container of an application's settings; 
    defaults to 'application_settings.SettingsBase' but should be given an application-specific value"""

    strict_mode: bool = False
    """Whether or not to apply strict mode. In strict mode, warnings rather than debug messages are logged when:
    1) parameters are accessed before a file is loaded
    2) parameters are missing from the loaded file
    Unknown parameters in the loaded file are logged as warnings, with and without strict mode."""

    @staticmethod
    def kind() -> ParameterKind:
        """Return ParameterKind.SETTINGS"""
        return ParameterKind.SETTINGS


@attributes_doc
@dataclass(frozen=True)
class ApplicationConfigSection(ApplicationSettingsContainerSectionBase):
    """Config parameters for the application_settings library package"""

    config_container_class: str = "application_settings.ConfigBase"
    """Class that defines the root container of an application config; 
    defaults to 'application_settings.ConfigBase' but should be given an application-specific value"""

    strict_mode: bool = False
    """Whether or not to apply strict mode. In strict mode, warnings rather than debug messages are logged when:
    1) parameters are accessed before a file is loaded
    2) parameters are missing from the loaded file
    Unknown parameters in the loaded file are logged as warnings without strict mode; in
    strict mode they are logged as errors and raise an UnknownParameterError. Also, a secret
    parameter whose value does not come from a reference (but from a default or a literal in
    the file) raises a SecretsError rather than logging a warning."""

    dotenv_file: str = ""
    """Path of a dotenv file whose variables can be used in references like '${env:VAR_NAME}';
    a relative path is relative to the folder of the config file. Empty means: no dotenv file.
    Real environment variables take precedence over the variables in the dotenv file.
    This parameter cannot itself contain references."""

    secrets_dir: str = ""
    """Path of the folder that holds the files that are used in references like '${secret:file_name}';
    a relative path is relative to the folder of the config file. Empty means: no secrets folder.
    This parameter cannot itself contain references."""

    @staticmethod
    def kind() -> ParameterKind:
        """Return ParameterKind.CONFIG"""
        return ParameterKind.CONFIG


_ALL_APPLICATION_SETTINGS_CONTAINER_SECTION_SINGLETONS: dict[
    int, ParameterContainerSectionProtocol
] = {}
"""Can hold the singleton for ApplicationSettingsSection and for ApplicationConfigSection"""


# TODO:
# - silence logging until application settings config has been loaded
