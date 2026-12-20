"""Module for handling configuration."""

from dataclasses import KW_ONLY
from typing import Self

from attributes_doc import attributes_doc
from pydantic.dataclasses import dataclass

from application_settings._private.file_operations import FileFormat
from application_settings.container_base import ParameterContainerBase
from application_settings.container_section_base import ParameterContainerSectionBase
from application_settings.parameter_kind import ParameterKind
from application_settings.parametrization import ApplicationConfigSection
from application_settings.type_notation_helper import PathOrStr


@dataclass(frozen=True)
class ConfigSectionBase(ParameterContainerSectionBase):
    """Base class for ConfigSection classes, implements the abstract methods of the base(s)"""

    @staticmethod
    def kind() -> ParameterKind:
        """Return ParameterKind.CONFIG"""
        return ParameterKind.CONFIG


@attributes_doc
@dataclass(frozen=True)
class ConfigBase(ParameterContainerBase):
    """Base class for main Config class, implements the abstract methods of the base(s)"""

    _: KW_ONLY
    application_config: ApplicationConfigSection = ApplicationConfigSection()
    """Holds the configuration parameters for application_settings"""

    @staticmethod
    def kind() -> ParameterKind:
        """Return ParameterKind.CONFIG"""
        return ParameterKind.CONFIG

    @staticmethod
    def default_file_format() -> FileFormat:
        """Return the default file format"""  # disable=duplicate-code
        return FileFormat.TOML

    @classmethod
    def load(
        cls, throw_if_file_not_found: bool = False, force_strict: bool = False
    ) -> Self:
        """Create a new singleton, try to load parameter values from file.

        force_strict=True applies strict mode to this load, whatever the file says;
        force_strict=False leaves it to the file. If a forced-strict load fails (raises), a
        later implicit load by get() is forced strict too, so that the invalid file cannot
        be silently used. This lasts until a load succeeds.

        Raises:
            FileNotFoundError: if throw_if_file_not_found == True and filepath() cannot be resolved
            TOMLDecodeError: if FileFormat == TOML and the file is not a valid toml document
            JSONDecodeError: if FileFormat == JSON and the file is not a valid json document
            ValidationError: if a parameter value in the file cannot be coerced into the specified parameter type
            UnknownParameterError: in strict mode, if the file has unknown parameters
            SecretsError: in strict mode, if a secret does not come from a reference
        """
        return cls._create_instance(throw_if_file_not_found, force_strict)

    @classmethod
    def set_filepath(
        cls, file_path: PathOrStr = "", load: bool = False, force_strict: bool = False
    ) -> None:
        """Set the path for the config file (a singleton) and optionally load it.

        force_strict is passed on to load().

        Raises:
            ValueError: if file_path is not a valid path for the OS running the code,
                or if force_strict is True while load is False
        """
        if not force_strict:
            super().set_filepath(file_path, load)
            return
        if not load:
            raise ValueError("force_strict only has an effect together with load=True")
        cls._store_filepath(file_path)
        cls.load(force_strict=True)
