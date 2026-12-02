"""Base class for a container (= root section) for configuration and settings."""

import logging
from abc import ABC, abstractmethod
from dataclasses import asdict
from pathlib import Path
from re import sub
from typing import Any, Self

from pathvalidate import is_valid_filepath

from application_settings.container_section_base import ParameterContainerSectionBase
from application_settings.parameter_kind import ParameterKind
from application_settings.parametrization import ApplicationConfigSection, log_level
from application_settings.type_notation_helper import PathOrStr

from ._private.file_operations import FileFormat
from ._private.file_operations import load as _do_load
from ._private.file_operations import save as _do_save
from ._private.references import ResolutionReport, resolve_config_data
from ._private.secret_checks import check_secrets

logger = logging.getLogger(__name__)


class ParameterContainerBase(ParameterContainerSectionBase, ABC):
    """Base class for Config and Settings container classes"""

    @staticmethod
    @abstractmethod
    def default_file_format() -> FileFormat:
        """Return the default file format"""
        # method added here because it is called by default_filename(cls)

    @classmethod
    def default_foldername(cls) -> str:
        """Return the class name without kind_string, lowercase, with a preceding dot and underscores to seperate words."""
        if (kind_str := cls.kind_string()) == cls.__name__:
            return f".{kind_str.lower()}"
        return (
            "."
            + sub(r"(?<!^)(?=[A-Z])", "_", cls.__name__.replace(kind_str, "")).lower()
        )

    @classmethod
    def default_filename(cls) -> str:
        """Return the kind_string, lowercase, with the extension that fits the file_format."""
        return f"{cls.kind_string().lower()}.{cls.default_file_format().value}"

    @classmethod
    def default_filepath(cls) -> Path | None:
        """Return the fully qualified default path for the config/settingsfile

        E.g. ~/.example/config.toml.
        If you prefer to not have a default path then overwrite this method and return None.
        """
        return Path.home() / cls.default_foldername() / cls.default_filename()

    @classmethod
    def set_filepath(cls, file_path: PathOrStr = "", load: bool = False) -> None:
        """Set the path for the file (a singleton).

        Raises:
            ValueError: if file_path is not a valid path for the OS running the code
        """

        path: Path | None = None
        if isinstance(file_path, Path):
            path = file_path.resolve()
        elif file_path:
            if is_valid_filepath(file_path, platform="auto"):
                path = Path(file_path).resolve()
            else:
                raise ValueError(
                    f"Given path: '{file_path}' is not a valid path for this OS"
                )

        if path:
            _ALL_PATHS[id(cls)] = path
        else:
            _ALL_PATHS.pop(id(cls), None)

        if load:
            cls.load()
        else:
            if cls._get() is not None:
                logger.info(
                    "The filepath is set, but no file has been loaded into the %s.",
                    cls.kind_string(),
                )

    @classmethod
    def filepath(cls) -> Path | None:
        """Return the path for the file that holds the config / settings."""
        return _ALL_PATHS.get(id(cls), cls.default_filepath())

    @classmethod
    def load(cls, throw_if_file_not_found: bool = False) -> Self:
        """Create a new singleton, try to load parameter values from file.

        Raises:
            FileNotFoundError: if throw_if_file_not_found == True and filepath() cannot be resolved
            TOMLDecodeError: if FileFormat == TOML and the file is not a valid toml document
            JSONDecodeError: if FileFormat == JSON and the file is not a valid json document
            ValidationError: if a parameter value in the file cannot be coerced into the specified parameter type
        """
        return cls._create_instance(throw_if_file_not_found)

    @classmethod
    def get_without_load(cls) -> None:
        """Get has been called on a section before a load was done; handle this."""
        logger.log(
            log_level(cls.kind()),
            "%s %s accessed before data has been loaded; will try implicit loading with %s.",
            cls.kind_string(),
            cls.__name__,
            cls.filepath(),
        )

    @classmethod
    def _create_instance(cls, throw_if_file_not_found: bool = False) -> Self:
        """Load stored data, instantiate the ParameterContainer with it, store it in the singleton and return it."""

        # get whatever is stored in the config/settings file
        data_stored = cls._get_saved_data(throw_if_file_not_found)
        report = ResolutionReport()
        if cls.kind() == ParameterKind.CONFIG and (path := cls.filepath()):
            # references are only supported for config, settings are written back to file
            data_stored, report = resolve_config_data(data_stored, path.parent)
        # instantiate the ParameterContainer with the stored data
        new_instance = cls._build(data_stored)
        # report before the secret check: a misspelled secret would show up as a default
        new_instance._report_deviations(data_stored, _is_strict(new_instance))
        if cls.kind() == ParameterKind.CONFIG:
            # check before storing, so that a failure does not replace the current config
            check_secrets(new_instance, data_stored, report, _is_strict(new_instance))
        return new_instance._set()

    @classmethod
    def set(cls, data: dict[str, Any]) -> Self:
        """Create a new dataclass instance using data and set the singleton.

        Raises:
            UnknownParameterError: if data for a config has unknown parameters and says
                to apply strict mode
            ValidationError: if a value cannot be coerced into the specified parameter type
        """
        new_instance = cls._build(data)
        new_instance._report_deviations(data, _is_strict(new_instance))
        return new_instance._set()

    def _save(self) -> Self:
        """Protected method to save the singleton to file."""
        if path := self.filepath():
            path.parent.mkdir(parents=True, exist_ok=True)
            # in self._set(), which normally is always executed, we ensured that
            # self is a dataclass instance
            _do_save(path, asdict(self))  # type: ignore[call-overload]
        else:
            # This situation can occur if no valid path was given as an argument, and
            # the default path is set to None.
            raise RuntimeError(
                f"No path specified for {self.kind_string().lower()} file, cannot be saved."
            )
        return self

    @classmethod
    def _get_saved_data(cls, throw_if_file_not_found: bool = False) -> dict[str, Any]:
        """Get the data stored in the parameter file"""
        return _do_load(cls.kind(), cls.filepath(), throw_if_file_not_found)


def _is_strict(container: ParameterContainerBase) -> bool:
    """Whether strict mode applies to this new container instance."""
    if container.kind() == ParameterKind.SETTINGS:
        # SettingsBase is no dataclass, so its application_settings is not read from the data
        return log_level(ParameterKind.SETTINGS) == logging.WARNING
    section = getattr(container, "application_config", None)
    return isinstance(section, ApplicationConfigSection) and section.strict_mode


_ALL_PATHS: dict[int, Path | None] = {}
