# pylint: disable=missing-module-docstring
# pylint: disable=missing-function-docstring
# pylint: disable=missing-class-docstring
import dataclasses
import importlib
import logging
import subprocess
import sys
from argparse import ArgumentParser
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from pydantic import (
    AliasChoices,
    AliasPath,
    ConfigDict,
    Field,
    StrictBool,
    ValidationError,
    model_validator,
)

from application_settings import (
    ApplicationConfigSection,
    ApplicationSettingsSection,
    ConfigBase,
    ConfigSectionBase,
    Secret,
    SecretsError,
    SettingsBase,
    SettingsSectionBase,
    UnknownParameterError,
    config_filepath_from_cli,
    dataclass,
    parameters_folderpath_from_cli,
)
from application_settings.container_section_base import (
    _ALL_CONTAINER_SECTION_SINGLETONS,
)
from application_settings.parametrization import (
    _ALL_APPLICATION_SETTINGS_CONTAINER_SECTION_SINGLETONS,
)

STRICT = "[application_config]\nstrict_mode = true\n"
VALUE = "do-not-show-this-value"
EXAMPLES = Path(__file__).parents[1] / "examples"


@pytest.fixture(autouse=True)
def clean_singletons() -> Iterator[None]:
    """A strict ApplicationConfigSection must not leak into other tests"""
    _ALL_CONTAINER_SECTION_SINGLETONS.clear()
    _ALL_APPLICATION_SETTINGS_CONTAINER_SECTION_SINGLETONS.clear()
    yield
    _ALL_CONTAINER_SECTION_SINGLETONS.clear()
    _ALL_APPLICATION_SETTINGS_CONTAINER_SECTION_SINGLETONS.clear()


@dataclass(frozen=True)
class Plain:
    n: int = 0


@dataclass(frozen=True)
class Inner(ConfigSectionBase):
    n: int = 0


@dataclass(frozen=True)
class Outer(ConfigSectionBase):
    n: int = 0
    inner: Inner = Inner()


@dataclass(frozen=True)
class StrConfig(ConfigBase):
    name: str = ""
    outer: Outer = Outer()
    optional: "Inner | None" = None
    items: list[Inner] = dataclasses.field(default_factory=list)
    by_name: dict[str, Inner] = dataclasses.field(default_factory=dict)
    plain: Plain = Plain()
    text: "Inner" = Inner()


@dataclass(frozen=True)
class AliasConfig(ConfigBase):
    aliased: Plain = Field(default=Plain(), alias="other-name")
    only_init: dataclasses.InitVar[int] = 0


@dataclass(frozen=True, config=ConfigDict(strict=True))
class PydanticStrictConfig(ConfigBase):
    n: int = 0


@dataclass(frozen=True)
class RenamingSection(ConfigSectionBase):
    new: int = 0

    @model_validator(mode="before")
    @classmethod
    def _rename(cls, data: Any) -> Any:
        # changes its input in place when it gets a table
        table = data if isinstance(data, dict) else data.kwargs
        if table and "old" in table:
            table["new"] = table.pop("old")
        return data


@dataclass(frozen=True)
class RenamingConfig(ConfigBase):
    section: RenamingSection = RenamingSection()

    @model_validator(mode="before")
    @classmethod
    def _rename(cls, data: Any) -> Any:
        # only handles what pydantic passes when a dataclass is instantiated
        if data.kwargs and "former" in data.kwargs:
            data.kwargs["section"] = data.kwargs.pop("former")
        return data


@dataclass(frozen=True)
class SecretConfig(ConfigBase):
    password: Secret[str] = Secret("default")


@dataclass(frozen=True)
class UiSection(SettingsSectionBase):
    n: int = 0


@dataclass(frozen=True)
class MySettings(SettingsBase):
    ui: UiSection = UiSection()


def _load(cls: type[ConfigBase], tmp_path: Path, content: str) -> ConfigBase:
    path = tmp_path / "config.toml"
    path.write_text(content, encoding="utf-8")
    cls.set_filepath(path)
    return cls.load()


@pytest.mark.parametrize(
    "content,unknown",
    [
        ("typo = 1\n", "typo"),
        ("[typo]\n", "typo"),
        ("[outer]\ntypo = 1\n", "outer.typo"),
        ("[outer.inner]\ntypo = 1\n", "outer.inner.typo"),
        ("[application_config]\nstrict_mod = true\n", "application_config.strict_mod"),
        ("[optional]\ntypo = 1\n", "optional.typo"),
        ("[[items]]\n[[items]]\ntypo = 1\n", "items.1.typo"),
        ("[by_name.a]\ntypo = 1\n", "by_name.a.typo"),
        ("[plain]\ntypo = 1\n", "plain.typo"),
        ("[text]\ntypo = 1\n", "text.typo"),
    ],
)
def test_unknown_key_raises_on_first_load(
    tmp_path: Path, content: str, unknown: str
) -> None:
    if "[application_config]" in content:
        content += "strict_mode = true\n"
    else:
        content += STRICT
    with pytest.raises(UnknownParameterError) as error:
        _load(StrConfig, tmp_path, content)
    assert unknown in str(error.value)


def test_all_unknown_keys_in_one_error_without_values(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    content = f'first = "{VALUE}"\n[outer]\nsecond = "{VALUE}"\n{STRICT}'
    with pytest.raises(UnknownParameterError) as error:
        _load(StrConfig, tmp_path, content)
    assert "first" in str(error.value)
    assert "outer.second" in str(error.value)
    assert VALUE not in str(error.value)
    assert VALUE not in caplog.text
    assert [r.levelno for r in caplog.records if "outer.second" in r.getMessage()] == [
        logging.ERROR
    ]


def test_failed_load_keeps_previous_config(tmp_path: Path) -> None:
    _load(StrConfig, tmp_path, 'name = "first"\n' + STRICT)
    with pytest.raises(UnknownParameterError):
        _load(StrConfig, tmp_path, 'name = "second"\ntypo = 1\n' + STRICT)
    assert StrConfig.get().name == "first"
    assert ApplicationConfigSection.get().strict_mode


def test_not_strict_logs_unknown_as_warning_also_after_a_strict_load(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _load(StrConfig, tmp_path, STRICT)
    caplog.clear()
    caplog.set_level(logging.DEBUG)
    _load(StrConfig, tmp_path, "[optional]\ntypo = 1\n")
    assert [r.levelno for r in caplog.records if "optional.typo" in r.getMessage()] == [
        logging.WARNING
    ]
    assert len([r for r in caplog.records if r.levelno >= logging.WARNING]) == 1


def test_defaults_are_warnings_on_first_strict_load(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _load(StrConfig, tmp_path, "[outer]\n" + STRICT)
    assert [
        r.levelno for r in caplog.records if "Parameter name " in r.getMessage()
    ] == [logging.WARNING]


def test_container_set(tmp_path: Path) -> None:
    StrConfig.set({"typo": 1})
    with pytest.raises(UnknownParameterError):
        StrConfig.set({"typo": 1, "application_config": {"strict_mode": True}})
    _load(StrConfig, tmp_path, STRICT)
    StrConfig.set({"typo": 1})  # the new instance is not strict


def test_section_set() -> None:
    Outer.set({"inner": {"typo": 1}})
    ApplicationConfigSection.set({"strict_mode": True})
    with pytest.raises(UnknownParameterError, match="inner.typo"):
        Outer.set({"inner": {"typo": 1}})


def test_application_config_section_set() -> None:
    ApplicationConfigSection.set({"typo": 1})
    with pytest.raises(UnknownParameterError, match="typo"):
        ApplicationConfigSection.set({"strict_mode": True, "typo": 1})


def test_set_with_section_instance_as_value() -> None:
    assert Outer.set({"inner": Inner(n=3)}).inner.n == 3
    assert StrConfig.set({"outer": Outer(n=4)}).outer.n == 4


def test_include_and_schema_are_not_unknown(tmp_path: Path) -> None:
    (tmp_path / "base.toml").write_text('name = "base"\n', encoding="utf-8")
    config = _load(
        StrConfig, tmp_path, '__include__ = "base.toml"\n"$schema" = "x"\n' + STRICT
    )
    assert isinstance(config, StrConfig)
    assert config.name == "base"


def test_unknown_key_in_included_file_raises(tmp_path: Path) -> None:
    (tmp_path / "base.toml").write_text("typo = 1\n", encoding="utf-8")
    with pytest.raises(UnknownParameterError, match="typo"):
        _load(StrConfig, tmp_path, '__include__ = "base.toml"\n' + STRICT)


def test_alias_and_init_var_are_not_unknown(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    _load(AliasConfig, tmp_path, "only_init = 1\n[other-name]\nn = 1\n" + STRICT)
    assert "nknown" not in caplog.text
    with pytest.raises(UnknownParameterError, match="other-name.typo"):
        _load(AliasConfig, tmp_path, "[other-name]\ntypo = 1\n" + STRICT)


def test_pydantic_strict_class_is_checked(tmp_path: Path) -> None:
    with pytest.raises(UnknownParameterError, match="typo"):
        _load(PydanticStrictConfig, tmp_path, "typo = 1\n" + STRICT)


@pytest.mark.parametrize("table", ["section", "former"])
def test_key_consumed_by_before_validator_is_not_unknown(
    tmp_path: Path, table: str
) -> None:
    config = _load(RenamingConfig, tmp_path, f"[{table}]\nold = 5\n" + STRICT)
    assert isinstance(config, RenamingConfig)
    assert config.section.new == 5


def test_unknown_key_is_reported_before_secret_problem(tmp_path: Path) -> None:
    with pytest.raises(UnknownParameterError, match="pasword"):
        _load(SecretConfig, tmp_path, f'pasword = "{VALUE}"\n' + STRICT)


def test_strict_settings_only_warn(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "settings.json"
    path.write_text(
        '{"application_settings": {"strict_mode": true}, "ui": {"typo": 1}}',
        encoding="utf-8",
    )
    MySettings.set_filepath(path)
    assert MySettings.load().application_settings.strict_mode
    assert ApplicationSettingsSection.get().strict_mode
    assert [r.levelno for r in caplog.records if "ui.typo" in r.getMessage()] == [
        logging.WARNING
    ]
    assert "Unknown parameter application_settings" not in caplog.text
    ApplicationConfigSection.set({"strict_mode": True})
    UiSection.set({"typo": 1})


def test_update_keeps_application_settings(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text('{"application_settings": {"strict_mode": true}}', encoding="utf-8")
    MySettings.set_filepath(path)
    MySettings.load()
    MySettings.update({"ui": {"n": 2}})
    reloaded = MySettings.load()
    assert reloaded.ui.n == 2
    assert reloaded.application_settings.strict_mode


def test_extra_allow_is_refused_and_dict_field_replaces_it(tmp_path: Path) -> None:
    """The example in the chapter on handling deviations"""

    @dataclass(frozen=True, config=ConfigDict(extra="allow"))
    class OldPluginSection(ConfigSectionBase):
        name: str = ""

    @dataclass(frozen=True)
    class PluginSection(ConfigSectionBase):
        name: str = ""
        options: dict[str, Any] = dataclasses.field(default_factory=dict)

    @dataclass(frozen=True)
    class OldConfig(ConfigBase):
        plugin: OldPluginSection = OldPluginSection()

    @dataclass(frozen=True)
    class NewConfig(ConfigBase):
        plugin: PluginSection = PluginSection()

    before = '[plugin]\nname = "x"\ncolor = "red"\n'
    _load(OldConfig, tmp_path, before)
    with pytest.raises(UnknownParameterError, match="plugin.color"):
        _load(OldConfig, tmp_path, before + STRICT)
    after = '[plugin]\nname = "x"\n[plugin.options]\ncolor = "red"\n'
    _load(NewConfig, tmp_path, after + STRICT)
    assert PluginSection.get().options["color"] == "red"


def test_module_with_postponed_annotations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "postponed_config.py").write_text(
        "from __future__ import annotations\n"
        "from application_settings import ConfigBase, ConfigSectionBase, dataclass\n"
        "@dataclass(frozen=True)\n"
        "class Sub(ConfigSectionBase):\n"
        "    n: int = 0\n"
        "@dataclass(frozen=True)\n"
        "class Root(ConfigBase):\n"
        "    sub: Sub = Sub()\n",
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(tmp_path)
    root = importlib.import_module("postponed_config").Root
    monkeypatch.delitem(sys.modules, "postponed_config")
    with pytest.raises(UnknownParameterError, match="sub.typo"):
        _load(root, tmp_path, "[sub]\ntypo = 1\n" + STRICT)


@pytest.mark.parametrize(
    "folder,module,class_name,filename",
    [
        ("quick_start/config", "config", "MyExampleConfig", "config.toml"),
        ("quick_start/settings", "settings", "MyExampleSettings", "settings.json"),
        ("recipes/loading", "app_config", "MyAppConfig", "config.toml"),
        ("recipes/secrets", "app_config", "SecretsExampleConfig", "config.toml"),
        (
            "recipes/initialization/my_application",
            "modules.wrongly_initialized_config",
            "WronglyInitializedConfig",
            "config.toml",
        ),
    ],
)
def test_example_files_load(
    folder: str, module: str, class_name: str, filename: str
) -> None:
    # a separate process, because the examples have modules with the same name
    code = (
        "import importlib, sys\n"
        "sys.path.insert(0, '.')\n"
        f"cls = getattr(importlib.import_module('{module}'), '{class_name}')\n"
        f"cls.set_filepath('{filename}', load=True)\n"
    )
    result = subprocess.run(
        [sys.executable, "-B", "-c", code],
        cwd=EXAMPLES / folder,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@dataclass(frozen=True)
class AliasedSection(ConfigSectionBase):
    first: int = 0
    second: int = 0


@dataclass(frozen=True)
class AliasKindsConfig(ConfigBase):
    plain: int = Field(default=0, alias="al-plain")
    validation: int = Field(default=0, validation_alias="al-validation")
    choices: int = Field(default=0, validation_alias=AliasChoices("one", "two"))
    path: int = Field(default=0, validation_alias=AliasPath("table", "key"))
    section: AliasedSection = Field(default=AliasedSection(), alias="al-section")


@dataclass(
    frozen=True, config=ConfigDict(alias_generator=str.upper, validate_by_name=True)
)
class GeneratedAliasConfig(ConfigBase):
    by_alias: int = 0
    by_name: int = 0


def _defaulted(caplog: pytest.LogCaptureFixture) -> set[str]:
    """The parameters, with their section, that are reported as default"""
    return {
        f"{record.args[0]}{record.args[1]}"
        for record in caplog.records
        if "initialized with default" in record.msg
        and isinstance(record.args, tuple)
        and "application_config" not in str(record.args[1])
    }


def test_parameter_set_via_alias_is_not_reported_as_default(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    content = (
        "al-plain = 1\nal-validation = 1\ntwo = 1\n[table]\nkey = 1\n"
        "[al-section]\nfirst = 1\n"
    )
    _load(AliasKindsConfig, tmp_path, content + STRICT)
    assert _defaulted(caplog) == {"second in section section"}
    caplog.clear()
    _load(GeneratedAliasConfig, tmp_path, "BY_ALIAS = 1\nby_name = 1\n" + STRICT)
    assert not _defaulted(caplog)


def test_name_that_is_not_accepted_is_reported_as_default(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    AliasKindsConfig.set({"plain": 1})
    assert "plain in the root section" in _defaulted(caplog)


@dataclass(frozen=True)
class ForcedConfig(ConfigBase):
    password: Secret[str] = Secret("default")
    application_config: ApplicationConfigSection = ApplicationConfigSection(
        config_container_class="my.ForcedConfig"
    )


@pytest.mark.parametrize("flag", ["", "[application_config]\nstrict_mode = false\n"])
def test_force_strict_overrides_the_file(tmp_path: Path, flag: str) -> None:
    path = tmp_path / "config.toml"
    path.write_text("typo = 1\n" + flag, encoding="utf-8")
    StrConfig.set_filepath(path)
    StrConfig.load()
    with pytest.raises(UnknownParameterError, match="typo"):
        StrConfig.load(force_strict=True)
    assert not StrConfig.get().application_config.strict_mode  # the previous one
    path.write_text(flag, encoding="utf-8")
    assert StrConfig.load(force_strict=True).application_config.strict_mode
    assert ApplicationConfigSection.get().strict_mode
    # without the flag, the file decides again
    assert not StrConfig.load().application_config.strict_mode


def test_force_strict_refuses_a_default_secret_and_keeps_class_defaults(
    tmp_path: Path,
) -> None:
    path = tmp_path / "config.toml"
    ForcedConfig.set_filepath(path)  # no file at all
    with pytest.raises(SecretsError, match="password"):
        ForcedConfig.load(force_strict=True)
    path.write_text('password = "${env:APPSET_PASSWORD}"\n', encoding="utf-8")
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("APPSET_PASSWORD", "x")
        section = ForcedConfig.load(force_strict=True).application_config
    assert section.strict_mode
    assert section.config_container_class == "my.ForcedConfig"


@dataclass(
    frozen=True, config=ConfigDict(alias_generator=str.upper, validate_by_name=True)
)
class UpperConfigSection(ApplicationConfigSection):
    my_opt: str = "default"


@dataclass(frozen=True)
class UpperSectionConfig(ConfigBase):
    application_config: UpperConfigSection = Field(
        default=UpperConfigSection(), alias="app"
    )


@pytest.mark.parametrize(
    "content",
    [
        '[app]\nMY_OPT = "file"\n',
        '[app]\nMY_OPT = "file"\nSTRICT_MODE = false\n',
        '[app]\nMY_OPT = "file"\nstrict_mode = false\n',
    ],
)
def test_force_strict_with_aliases_in_the_section(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, content: str
) -> None:
    path = tmp_path / "config.toml"
    path.write_text(content, encoding="utf-8")
    UpperSectionConfig.set_filepath(path, load=True, force_strict=True)
    section = UpperSectionConfig.get().application_config
    assert section.strict_mode
    assert section.my_opt == "file"
    assert "nknown" not in caplog.text
    assert "Parameter my_opt " not in caplog.text
    assert "Parameter strict_mode " not in caplog.text
    assert "Parameter secrets_dir " in caplog.text


def test_set_filepath_with_force_strict(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text("typo = 1\n", encoding="utf-8")
    StrConfig.set_filepath(path)
    with pytest.raises(ValueError, match="load=True"):
        StrConfig.set_filepath(tmp_path / "other.toml", force_strict=True)
    assert StrConfig.filepath() == path.resolve()
    with pytest.raises(UnknownParameterError):
        StrConfig.set_filepath(path, load=True, force_strict=True)
    StrConfig.set_filepath(path, load=True)


def test_get_after_a_failed_forced_load_is_forced(tmp_path: Path) -> None:
    @dataclass(frozen=True)
    class NeverLoaded(ConfigBase):
        n: int = 0

    path = tmp_path / "config.toml"
    path.write_text("typo = 1\n", encoding="utf-8")
    with pytest.raises(UnknownParameterError):
        NeverLoaded.set_filepath(path, load=True, force_strict=True)
    for _ in range(2):
        with pytest.raises(UnknownParameterError):
            NeverLoaded.get()
    # an explicit load leaves it to the file again
    NeverLoaded.load()
    assert not NeverLoaded.get().application_config.strict_mode


@dataclass(frozen=True)
class CliConfig(ConfigBase):
    n: int = 0

    @classmethod
    def default_filepath(cls) -> Path | None:
        return Path("config.toml").resolve()


@pytest.mark.parametrize("given_on_cli", [True, False])
def test_config_filepath_from_cli_with_force_strict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, given_on_cli: bool
) -> None:
    # without a path on the command line, the default file must be loaded strictly
    CliConfig.set_filepath()
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.toml").write_text("typo = 1\n", encoding="utf-8")
    argv = ["app", "-c", "config.toml"] if given_on_cli else ["app"]
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(UnknownParameterError):
        config_filepath_from_cli(
            CliConfig, ArgumentParser(), load=True, force_strict=True
        )
    with pytest.raises(ValueError, match="load=True"):
        config_filepath_from_cli(CliConfig, ArgumentParser(), force_strict=True)


@pytest.mark.parametrize("given_on_cli", [True, False])
def test_parameters_folderpath_from_cli_with_force_strict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, given_on_cli: bool
) -> None:
    CliConfig.set_filepath()
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.toml").write_text("typo = 1\n", encoding="utf-8")
    argv = ["app", "-p", "."] if given_on_cli else ["app"]
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(UnknownParameterError):
        parameters_folderpath_from_cli(
            CliConfig, MySettings, ArgumentParser(), load=True, force_strict=True
        )


@pytest.mark.parametrize(
    "from_cli", [config_filepath_from_cli, parameters_folderpath_from_cli]
)
def test_force_strict_from_cli_without_class_and_path_raises(
    monkeypatch: pytest.MonkeyPatch, from_cli: Callable[..., ArgumentParser]
) -> None:
    monkeypatch.setattr(sys, "argv", ["app"])
    with pytest.raises(ValueError, match="force_strict cannot be applied"):
        from_cli(parser=ArgumentParser(), load=True, force_strict=True)


@dataclass(frozen=True)
class StrictTypeConfig(ConfigBase):
    flag: StrictBool = False


_RUNS: list[None] = []
_SECOND_RUN_ERROR: dict[str, type[Exception]] = {"type": ValueError}


@dataclass(frozen=True)
class OnceSection(ConfigSectionBase):
    n: int = 0

    @model_validator(mode="before")
    @classmethod
    def _only_once(cls, data: Any) -> Any:
        _RUNS.append(None)
        if len(_RUNS) > 1:
            raise _SECOND_RUN_ERROR["type"](VALUE)
        return data


@dataclass(frozen=True)
class OnceConfig(ConfigBase):
    once: OnceSection = OnceSection()


@pytest.mark.parametrize("error", [ValueError, RuntimeError, StopIteration])
@pytest.mark.parametrize("strict", [True, False])
def test_check_that_cannot_be_done_is_reported(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    strict: bool,
    error: type[Exception],
) -> None:
    """A validator that fails the second time must not hide an unknown parameter"""
    _RUNS.clear()
    monkeypatch.setitem(_SECOND_RUN_ERROR, "type", error)
    content = "[once]\ntypo = 1\n" + (STRICT if strict else "")
    if strict:
        with pytest.raises(UnknownParameterError, match="fails for: ") as excinfo:
            _load(OnceConfig, tmp_path, content)
        assert VALUE not in str(excinfo.value)
    else:
        _load(OnceConfig, tmp_path, content)
    assert "cannot be checked" in caplog.text
    assert VALUE not in caplog.text


@pytest.mark.parametrize("content", ["flag = true\n", "[application_config]\n"])
def test_forced_strict_mode_is_not_reported_as_default(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, content: str
) -> None:
    path = tmp_path / "config.toml"
    path.write_text(content, encoding="utf-8")
    StrictTypeConfig.set_filepath(path, load=True, force_strict=True)
    assert "Parameter dotenv_file" in caplog.text
    assert "Parameter strict_mode" not in caplog.text
    assert StrictTypeConfig.get().application_config.strict_mode


@pytest.mark.parametrize("force_strict", [True, False])
def test_long_option_with_inner_dash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, force_strict: bool
) -> None:
    path = tmp_path / "given.toml"
    path.write_text("flag = true\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["app", "--config-file", str(path)])
    config_filepath_from_cli(
        StrictTypeConfig,
        parser=ArgumentParser(),
        long_option="--config-file",
        load=True,
        force_strict=force_strict,
    )
    assert StrictTypeConfig.filepath() == path.resolve()
    assert StrictTypeConfig.get().flag


def test_reference_cannot_fill_a_strict_type(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The limit that the documentation states"""
    monkeypatch.setenv("MY_FLAG", "true")
    with pytest.raises(ValidationError, match="flag"):
        _load(StrictTypeConfig, tmp_path, 'flag = "${env:MY_FLAG}"\n')


@dataclass(frozen=True)
class OwnConfigSection(ApplicationConfigSection):
    extra_setting: int = 0


@dataclass(frozen=True)
class OwnSectionConfig(ConfigBase):
    application_config: OwnConfigSection = OwnConfigSection()


@dataclass(frozen=True)
class OwnSettingsSection(ApplicationSettingsSection):
    extra_setting: int = 0


@dataclass(frozen=True)
class OwnSectionSettings(SettingsBase):
    application_settings: OwnSettingsSection = OwnSettingsSection()


def test_subclass_of_application_config_section_counts_for_a_section(
    tmp_path: Path,
) -> None:
    _load(OwnSectionConfig, tmp_path, STRICT)
    with pytest.raises(UnknownParameterError):
        Inner.set({"typo": 1})
    assert ApplicationConfigSection.get() is OwnSectionConfig.get().application_config
    # a later, lenient load replaces it
    _load(OwnSectionConfig, tmp_path, "")
    Inner.set({"typo": 1})


def test_subclass_of_application_settings_section_counts_for_a_section(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "settings.json"
    path.write_text('{"application_settings": {"strict_mode": true}}', encoding="utf-8")
    OwnSectionSettings.set_filepath(path, load=True)
    caplog.clear()
    UiSection.set({"n": 1})
    assert ApplicationSettingsSection.get().strict_mode
    UiSection.set({"typo": 1})
    assert "initialized with default value" in caplog.text


@dataclass(frozen=True)
class UnionMemberA:
    a: int = 0


@dataclass(frozen=True)
class UnionMemberB:
    required: int
    b: int = 0


@dataclass(frozen=True)
class UnionConfig(ConfigBase):
    one: UnionMemberA | UnionMemberB | str = ""
    items: list[UnionMemberA | UnionMemberB] = dataclasses.field(default_factory=list)
    nested: list[UnionMemberA] | UnionMemberA = dataclasses.field(default_factory=list)


@pytest.mark.parametrize(
    "data, paths",
    [
        ({"one": {"a": 1, "zz": 2}}, "one.UnionMemberA.zz"),
        ({"one": {"required": 1, "zz": 2}}, "one.UnionMemberB.zz"),
        ({"items": [{"a": 1, "zz": 2}]}, "items.0.UnionMemberA.zz"),
        ({"nested": [{"zz": 2}]}, "nested.list[UnionMemberA].0.zz"),
        # as good a match for both: pydantic takes the first one
        ({"items": [{"a": 1, "required": 1}]}, "items.0.UnionMemberA.required"),
    ],
)
def test_union_does_not_report_valid_keys_as_unknown(
    data: dict[str, Any], paths: str
) -> None:
    with pytest.raises(UnknownParameterError) as error:
        UnionConfig.set({"application_config": {"strict_mode": True}} | data)
    assert str(error.value) == f"Unknown parameter(s): {paths}"
