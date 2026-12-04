# pylint: disable=missing-module-docstring
# pylint: disable=missing-function-docstring
# pylint: disable=missing-class-docstring
from pathlib import Path

import pytest

from application_settings import ConfigBase, ConfigSectionBase, dataclass


@dataclass(frozen=True)
class ConnectionSection(ConfigSectionBase):
    host: str = "localhost"


@dataclass(frozen=True)
class DatabaseSection(ConfigSectionBase):
    name: str = "main.db"
    connection: ConnectionSection = ConnectionSection()


def database_name(section: type[DatabaseSection] = DatabaseSection) -> str:
    return section.get().name


@dataclass(frozen=True)
class AuditDatabaseSection(DatabaseSection):
    pass


@dataclass(frozen=True)
class MyAppConfig(ConfigBase):
    database: DatabaseSection = DatabaseSection()
    audit_database: AuditDatabaseSection = AuditDatabaseSection()
    spare_database: DatabaseSection = DatabaseSection()


def test_more_than_one_set_of_parameters(tmp_path: Path) -> None:
    """The ways that the chapter on usage in a library package describes"""
    path = tmp_path / "config.toml"
    path.write_text(
        "".join(
            f'[{table}]\nname = "{table}.db"\n[{table}.connection]\nhost = "{table}"\n'
            for table in ("database", "audit_database", "spare_database")
        ),
        encoding="utf-8",
    )
    MyAppConfig.set_filepath(path, load=True)
    config = MyAppConfig.get()

    # a subclass has its own get()
    assert database_name(AuditDatabaseSection) == "audit_database.db"
    # each attribute keeps its own values, get() returns the one that was stored last
    assert config.database.name == "database.db"
    assert database_name() == "spare_database.db"
    # nested sections are shared, so they have to be read through their parent
    assert AuditDatabaseSection.get().connection.host == "audit_database"
    assert ConnectionSection.get().host == "spare_database"


def test_subclass_of_a_section_needs_the_decorator() -> None:
    class Undecorated(DatabaseSection):
        pass

    with pytest.raises(TypeError, match="dataclass"):
        Undecorated.set({})
