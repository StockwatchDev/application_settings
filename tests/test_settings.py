# pylint: disable=missing-module-docstring
# pylint: disable=missing-function-docstring
# pylint: disable=consider-alternative-union-syntax
import sys
from pathlib import Path
from typing import Annotated, Any, Literal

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
from application_settings._private.json_file_operations import load_json, save_json
from application_settings._private.toml_file_operations import load_toml, save_toml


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


@dataclass(frozen=True, config=ConfigDict(validate_by_name=True))
class ByNameSection(SettingsSectionBase):
    user_name: str = Field(default="default", alias="userName")


@dataclass(frozen=True)
class SavedSettings(SettingsBase):
    aliased: AliasedSection = Field(default=AliasedSection(), alias="aliasedSection")
    items: list[AliasedSection] = Field(default_factory=list)
    by_key: dict[str, AliasedSection] = Field(default_factory=dict)
    by_name: ByNameSection = ByNameSection()


@pytest.mark.parametrize("filename", ["settings.json", "settings.toml"])
def test_aliased_settings_survive_a_reload(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, filename: str
) -> None:
    SavedSettings.set_filepath(tmp_path / filename)
    aliased = {"userName": "alice", "other": "bob", "a": {"b": 7}}
    SavedSettings.set({"aliasedSection": aliased, "items": [aliased]})
    saved = SavedSettings.update(
        {"by_key": {"k": aliased}, "by_name": {"user_name": "carol"}}
    )
    caplog.clear()
    assert SavedSettings.load() == saved
    assert saved.aliased.deep == 7
    assert "Unknown parameter" not in caplog.text


@pytest.mark.parametrize(
    "content",
    ['{"by_name": {"userName": "old"}}', '{"aliasedSection": {"other": "old"}}'],
)
def test_update_wins_from_a_key_that_is_in_the_file(
    tmp_path: Path, content: str
) -> None:
    """The file keeps its keys; what is saved has to take precedence over them"""
    path = tmp_path / "settings.json"
    path.write_text(content, encoding="utf-8")
    SavedSettings.set_filepath(path, load=True)
    saved = SavedSettings.update(
        {"by_name": {"user_name": "new"}, "aliased": {"other_name": "new"}}
    )
    assert SavedSettings.load() == saved


@dataclass(frozen=True, config=ConfigDict(validate_by_name=True))
class ByNameParent(SettingsSectionBase):
    child_section: ByNameSection = Field(default=ByNameSection(), alias="childSection")


@dataclass(frozen=True, config=ConfigDict(validate_by_name=True))
class ByNameSettings(SettingsBase):
    parent_section: ByNameParent = Field(default=ByNameParent(), alias="parentSection")
    by_key: dict[str, ByNameSection] = Field(default_factory=dict)


@pytest.mark.parametrize("filename", ["settings.json", "settings.toml"])
def test_save_removes_field_names_next_to_aliases(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, filename: str
) -> None:
    path = tmp_path / filename
    loader, saver = (
        (load_json, save_json) if path.suffix == ".json" else (load_toml, save_toml)
    )
    child = {"user_name": "alice", "unknown": 1}
    saver(path, {"parent_section": {"child_section": child}, "by_key": {"k": child}})
    ByNameSettings.set_filepath(path, load=True)
    saved = ByNameSettings.update({})
    content = loader(path)
    # what is not known, e.g. from a newer version of the application, is kept
    expected = {"userName": "alice", "unknown": 1}
    assert content["parentSection"] == {"childSection": expected}
    assert content["by_key"] == {"k": expected}
    assert "parent_section" not in content
    caplog.clear()
    assert ByNameSettings.load() == saved
    assert "user_name" not in caplog.text


def test_save_removes_a_field_name_that_is_not_read(tmp_path: Path) -> None:
    """The alias takes precedence; the value under the name must not come back"""
    path = tmp_path / "settings.json"
    save_json(
        path,
        {
            "by_key": {"k": {"userName": "alias", "user_name": "name"}},
            "parent_section": {"childSection": {"userName": "not read"}},
            "parentSection": {},
        },
    )
    ByNameSettings.set_filepath(path, load=True)
    saved = ByNameSettings.update({})
    content = load_json(path)
    assert content["by_key"] == {"k": {"userName": "alias"}}
    assert content["parentSection"] == {"childSection": {"userName": "default"}}
    assert "parent_section" not in content
    assert ByNameSettings.load() == saved


@pytest.mark.parametrize(
    "changes, path",
    [
        ({"othr": 5}, "othr"),
        ({"aliased": {"cnt": 1}}, "aliased.cnt"),
        ({"aliasedSection": {"cnt": 1}}, "aliasedSection.cnt"),
        ({"sub": {"setting4": 1}}, "sub.setting4"),
        ({"by_key": {"k": {"cnt": 1}}}, "by_key.k.cnt"),
        ({"by_key": {"new": {"cnt": 1}}}, "by_key.new.cnt"),
    ],
)
def test_update_warns_about_an_unknown_parameter(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    changes: dict[str, Any],
    path: str,
) -> None:
    _merge_settings(tmp_path)
    caplog.clear()
    MergeSettings.update(changes)
    warnings = [m for m in caplog.messages if "parameter" in m]
    assert warnings == [f"Unknown parameter {path}."]


@pytest.mark.parametrize(
    "changes",
    [{}, {"aliased": {"userName": "carol", "a": {"b": 1}}}, {"aliased": {"deep": 1}}],
)
def test_update_does_not_warn_about_known_parameters(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, changes: dict[str, Any]
) -> None:
    _merge_settings(tmp_path)
    caplog.clear()
    MergeSettings.update(changes)
    assert "Unknown parameter" not in caplog.text


@dataclass(frozen=True)
class Tcp:
    kind: Literal["tcp"] = "tcp"
    host: str = "localhost"
    port: int = 1


@dataclass(frozen=True)
class Serial:
    kind: Literal["serial"] = "serial"
    dev: str = ""


@dataclass(frozen=True)
class UnionSettings(SettingsBase):
    plain: Tcp | Serial = Tcp()
    tagged: Annotated[Tcp | Serial, Field(discriminator="kind")] = Tcp()
    by_name: dict[str, Tcp | Serial] = Field(default_factory=lambda: {"a": Tcp()})


@pytest.mark.parametrize(
    "change", [{"kind": "serial", "dev": "x"}, {"dev": "x"}, {"kind": "serial"}]
)
def test_update_switches_to_another_member_of_a_union(
    tmp_path: Path, change: dict[str, Any]
) -> None:
    UnionSettings.set_filepath(tmp_path / "settings.json")
    UnionSettings.set({})
    new = UnionSettings.update(
        {
            "plain": change,
            "tagged": {"kind": "serial"} | change,
            "by_name": {"a": change},
        }
    )
    expected = Serial(dev=change.get("dev", ""))
    assert new.plain == new.tagged == new.by_name["a"] == expected
    assert UnionSettings.load() == new


def test_update_within_a_member_of_a_union(tmp_path: Path) -> None:
    UnionSettings.set_filepath(tmp_path / "settings.json")
    UnionSettings.set({"plain": {"host": "h"}})
    assert UnionSettings.update({"plain": {"port": 2}}).plain == Tcp(host="h", port=2)
    assert UnionSettings.update({"plain": {"typo": 1}}).plain == Tcp(host="h", port=2)
    with pytest.raises(ValidationError):
        UnionSettings.update({"plain": {"port": "no number"}})


def test_save_json_with_a_lone_surrogate(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    save_json(path, {"name": "a\udcff", "other": "\u00e9"})
    assert load_json(path) == {"name": "a\udcff", "other": "\u00e9"}
