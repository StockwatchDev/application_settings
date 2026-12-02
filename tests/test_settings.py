# pylint: disable=missing-module-docstring
# pylint: disable=missing-function-docstring
# pylint: disable=consider-alternative-union-syntax
import sys
from pathlib import Path
from typing import Any

import pytest
from pydantic import AliasChoices, AliasPath, ConfigDict, Field

from application_settings import (
    ConfigBase,
    SettingsBase,
    SettingsSectionBase,
    ValidationError,
    dataclass,
    parameters_folderpath_from_cli,
    settings_filepath_from_cli,
)


@dataclass(frozen=True)
class AnExample1SettingsSubSection(SettingsSectionBase):
    """Example 1 of a Settings section"""

    setting3: float = 3.3


@dataclass(frozen=True)
class AnExample1SettingsSection(SettingsSectionBase):
    """Example 1 of a Settings section"""

    setting1: str = "setting1"
    setting2: int = 2
    subsec: AnExample1SettingsSubSection = AnExample1SettingsSubSection()


@dataclass(frozen=True)
class AnExample1Settings(SettingsBase):
    """Example Settings"""

    section1: AnExample1SettingsSection = AnExample1SettingsSection()


@dataclass(frozen=True)
class Config(ConfigBase):
    """Config class def"""


def test_kind_string() -> None:
    assert AnExample1SettingsSection.kind_string() == "Settings"


def test_paths() -> None:
    # default_filepath:
    if the_path := AnExample1Settings.default_filepath():
        assert the_path.parts[-1] == "settings.json"
        assert the_path.parts[-2] == ".an_example1"
    else:
        assert False


def test_settings_cmdline(monkeypatch: pytest.MonkeyPatch) -> None:
    # test without commandline arguments
    # - this works, but not together with the last 4 lines
    # monkeypatch.setattr(sys, "argv", ["bla"])
    # settings_filepath_from_cli(AnExample1Settings, short_option="-k")
    # assert AnExample1Settings.filepath() == AnExample1Settings.default_filepath()
    some_path = Path.home() / "ProgramData" / "test" / "settings.json"
    monkeypatch.setattr(sys, "argv", ["bla", "-g", str(some_path)])
    settings_filepath_from_cli(AnExample1Settings, short_option="-g")
    assert str(AnExample1Settings.filepath()) == str(some_path)


def test_parameters_cmdline(monkeypatch: pytest.MonkeyPatch) -> None:
    # test without commandline arguments
    # - this works, but not together with the last 4 lines
    # monkeypatch.setattr(sys, "argv", ["bla"])
    # parameters_folderpath_from_cli(Config, AnExample1Settings)
    # assert Config.filepath() == Config.default_filepath()
    # assert AnExample1Settings.filepath() == AnExample1Settings.default_filepath()
    some_path = Path.home() / "ProgramData" / "test"
    monkeypatch.setattr(sys, "argv", ["bla", "-y", str(some_path)])
    parameters_folderpath_from_cli(Config, AnExample1Settings, short_option="-y")
    assert str(Config.filepath()) == str(some_path / "config.toml")
    assert str(AnExample1Settings.filepath()) == str(some_path / "settings.json")


def test_update(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:

    def mock_default_filepath() -> Path | None:
        return None

    monkeypatch.setattr(AnExample1Settings, "default_filepath", mock_default_filepath)
    AnExample1Settings.set_filepath("")
    AnExample1Settings.load()
    assert AnExample1Settings.get().section1.setting1 == "setting1"
    assert AnExample1Settings.get().section1.setting2 == 2
    with pytest.raises(RuntimeError):
        # no path specified and attempting to save, that will raise a runtime error
        new_settings = AnExample1Settings.update(
            {"section1": {"setting1": "new s1", "setting2": 222}}
        )
    tmp_filepath = (
        tmp_path
        / AnExample1Settings.default_foldername()
        / AnExample1Settings.default_filename()
    )
    AnExample1Settings.set_filepath(tmp_filepath)
    new_settings = AnExample1Settings.update(
        {"section1": {"setting1": "new s1", "setting2": 222}}
    )

    assert new_settings.section1.setting1 == "new s1"
    assert AnExample1Settings.get().section1.setting2 == 222


def test_update_json(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:

    def mock_default_filepath() -> Path | None:
        return None

    monkeypatch.setattr(AnExample1Settings, "default_filepath", mock_default_filepath)
    AnExample1Settings.set_filepath("")
    AnExample1Settings.load()
    assert AnExample1Settings.get().section1.setting1 == "setting1"
    assert AnExample1Settings.get().section1.setting2 == 2
    tmp_filepath = (
        tmp_path
        / AnExample1Settings.default_foldername()
        / AnExample1Settings.default_filename()
    )
    AnExample1Settings.set_filepath(tmp_filepath)
    AnExample1Settings.update({"section1": {"setting1": "new s1a", "setting2": 333}})

    AnExample1Settings.load()
    assert AnExample1Settings.get().section1.setting1 == "new s1a"
    assert AnExample1Settings.get().section1.setting2 == 333


def test_update_toml(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:

    def mock_default_filepath() -> Path | None:
        return None

    monkeypatch.setattr(AnExample1Settings, "default_filepath", mock_default_filepath)
    AnExample1Settings.set_filepath("")
    AnExample1Settings.load()
    assert AnExample1Settings.get().section1.setting1 == "setting1"
    assert AnExample1Settings.get().section1.setting2 == 2
    tmp_filepath = (
        tmp_path
        / AnExample1Settings.default_foldername()
        / AnExample1Settings.default_filename().replace("json", "toml")
    )
    AnExample1Settings.set_filepath(tmp_filepath)
    AnExample1Settings.update(
        {"section1": {"subsec": {"setting3": 4.44, "extra thing": True}}}
    )

    AnExample1Settings.load()
    assert AnExample1Settings.get().section1.subsec.setting3 == 4.44
    assert AnExample1Settings.get().section1.subsec.setting3 == 4.44


def test_update_ini(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:

    def mock_default_filepath() -> Path | None:
        return None

    monkeypatch.setattr(AnExample1Settings, "default_filepath", mock_default_filepath)
    AnExample1Settings.set_filepath("")
    AnExample1Settings.load()
    assert AnExample1Settings.get().section1.setting1 == "setting1"
    assert AnExample1Settings.get().section1.setting2 == 2
    tmp_filepath = (
        tmp_path
        / AnExample1Settings.default_foldername()
        / AnExample1Settings.default_filename().replace("json", "ini")
    )
    AnExample1Settings.set_filepath(tmp_filepath)
    new_settings = AnExample1Settings.update(
        {"section1": {"setting1": "new s1a", "setting2": 333}}
    )

    # new settings have been applied but not stored to file
    assert new_settings.section1.setting1 == "new s1a"
    assert AnExample1Settings.get().section1.setting2 == 333
    assert "Unknown file format" in caplog.records[-1].msg
    assert "given in" in caplog.records[-1].msg
    AnExample1Settings.load()
    assert AnExample1Settings.get().section1.setting1 == "setting1"
    assert AnExample1Settings.get().section1.setting2 == 2


def test_update_create_file_failed(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def mock_touch(_: Any) -> None:
        return None

    monkeypatch.setattr(Path, "touch", mock_touch)
    some_path = Path.home() / "ProgramData" / "test" / "nonexistingfile.json"
    AnExample1Settings.set_filepath(some_path)
    AnExample1Settings.update({"section1": {"subsec": {"setting3": 5.55}}})
    assert "Creation of file " in caplog.records[-1].msg
    assert " failed." in caplog.records[-1].msg


def _fresh_settings(tmp_path: Path) -> None:
    AnExample1Settings.set_filepath(tmp_path / "settings.json")
    AnExample1Settings.load()


def test_update_keeps_the_fields_of_a_section_that_are_left_out(
    tmp_path: Path,
) -> None:
    _fresh_settings(tmp_path)
    AnExample1Settings.update({"section1": {"setting1": "changed"}})
    AnExample1Settings.update({"section1": {"setting2": 5}})
    section1 = AnExample1Settings.get().section1
    assert (section1.setting1, section1.setting2) == ("changed", 5)


def test_update_keeps_the_fields_around_a_nested_section(tmp_path: Path) -> None:
    _fresh_settings(tmp_path)
    AnExample1Settings.update({"section1": {"setting1": "changed"}})
    AnExample1Settings.update({"section1": {"subsec": {"setting3": 4.4}}})
    section1 = AnExample1Settings.get().section1
    assert (section1.setting1, section1.subsec.setting3) == ("changed", 4.4)


def test_update_saves_the_merged_values(tmp_path: Path) -> None:
    _fresh_settings(tmp_path)
    AnExample1Settings.update({"section1": {"setting1": "changed"}})
    AnExample1Settings.update({"section1": {"setting2": 5}})
    AnExample1Settings.load()
    section1 = AnExample1Settings.get().section1
    assert (section1.setting1, section1.setting2) == ("changed", 5)


@dataclass(frozen=True)
class AliasedSection(SettingsSectionBase):
    user_name: str = Field(default="default", alias="userName")
    other_name: str = Field(
        default="default", validation_alias=AliasChoices("otherName", "other")
    )
    deep: int = Field(default=0, validation_alias=AliasPath("a", "b"))
    count: int = 0


@dataclass(frozen=True)
class ExtendedSubSection(AnExample1SettingsSubSection):
    extra_setting: int = 0


@dataclass(frozen=True, config=ConfigDict(strict=True))
class PydanticStrictSection(SettingsSectionBase):
    n: int = 0


@dataclass(frozen=True)
class MergeSettings(SettingsBase):
    aliased: AliasedSection = Field(default=AliasedSection(), alias="aliasedSection")
    sub: AnExample1SettingsSubSection = AnExample1SettingsSubSection()
    by_key: dict[str, AliasedSection] = Field(default_factory=dict)
    strict: PydanticStrictSection = PydanticStrictSection()
    other: int = 0


def _merge_settings(tmp_path: Path) -> None:
    MergeSettings.set_filepath(tmp_path / "settings.json")
    aliased = {"userName": "alice", "other": "bob", "a": {"b": 7}}
    MergeSettings.set({"aliasedSection": aliased, "by_key": {"k": aliased}})


@pytest.mark.parametrize(
    "changes",
    [
        {"other": 5},
        {"aliased": {"count": 1}},
        {"aliasedSection": {"count": 1}},
        {"by_key": {"k": {"count": 1}}},
    ],
)
def test_update_keeps_aliased_fields(tmp_path: Path, changes: dict[str, Any]) -> None:
    _merge_settings(tmp_path)
    updated = MergeSettings.update(changes)
    for section in (updated.aliased, updated.by_key["k"]):
        assert (section.user_name, section.other_name, section.deep) == (
            "alice",
            "bob",
            7,
        )


@pytest.mark.parametrize("key", ["user_name", "userName"])
def test_update_of_an_aliased_field(tmp_path: Path, key: str) -> None:
    _merge_settings(tmp_path)
    updated = MergeSettings.update({"aliased": {key: "carol"}})
    assert (updated.aliased.user_name, updated.aliased.other_name) == ("carol", "bob")


def test_update_keeps_the_class_of_a_nested_instance(tmp_path: Path) -> None:
    MergeSettings.set_filepath(tmp_path / "settings.json")
    MergeSettings.set({"sub": ExtendedSubSection(extra_setting=3)})
    assert MergeSettings.update({"other": 5}).sub == ExtendedSubSection(extra_setting=3)
    updated = MergeSettings.update({"sub": {"setting3": 1.0}})
    assert updated.sub == ExtendedSubSection(setting3=1.0, extra_setting=3)


@pytest.mark.parametrize(
    "changes",
    [{"other": "no number"}, {"strict": {"n": "1"}}, {"sub": {"setting3": []}}],
)
def test_update_still_validates(tmp_path: Path, changes: dict[str, Any]) -> None:
    _merge_settings(tmp_path)
    with pytest.raises(ValidationError):
        MergeSettings.update(changes)
