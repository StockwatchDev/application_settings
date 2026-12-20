# pylint: disable=missing-module-docstring
# pylint: disable=missing-function-docstring
import json
import logging
import os
import sys
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from application_settings._private.json_file_operations import load_json, save_json
from application_settings._private.toml_file_operations import load_toml, save_toml

Saver = Callable[[Path, dict[str, Any]], None]
Loader = Callable[[Path], dict[str, Any]]

FORMATS = pytest.mark.parametrize(
    "suffix, saver, loader",
    [(".json", save_json, load_json), (".toml", save_toml, load_toml)],
    ids=["json", "toml"],
)
UTILS = "application_settings._private.file_operations_utils"


def _saved_file(tmp_path: Path, suffix: str, saver: Saver) -> Path:
    path = tmp_path / f"settings{suffix}"
    path.touch()
    saver(path, {"name": "old", "port": 1})
    return path


@FORMATS
def test_a_failed_save_keeps_the_old_file(
    tmp_path: Path, suffix: str, saver: Saver, loader: Loader
) -> None:
    path = _saved_file(tmp_path, suffix, saver)
    old_text = path.read_bytes()
    with pytest.raises(TypeError):
        saver(path, {"name": object()})
    assert path.read_bytes() == old_text
    assert loader(path) == {"name": "old", "port": 1}
    assert list(tmp_path.iterdir()) == [path]


@FORMATS
def test_a_save_leaves_only_the_file(
    tmp_path: Path, suffix: str, saver: Saver, loader: Loader
) -> None:
    path = _saved_file(tmp_path, suffix, saver)
    saver(path, {"port": 2})
    assert loader(path) == {"name": "old", "port": 2}
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.skipif(sys.platform == "win32", reason="permissions are POSIX only")
@FORMATS
def test_a_save_keeps_the_permissions(
    tmp_path: Path, suffix: str, saver: Saver, loader: Loader
) -> None:
    path = _saved_file(tmp_path, suffix, saver)
    path.chmod(0o644)
    saver(path, {"port": 2})
    assert path.stat().st_mode & 0o777 == 0o644
    assert loader(path)["port"] == 2


@FORMATS
def test_a_save_retries_while_the_file_is_locked(
    tmp_path: Path,
    suffix: str,
    saver: Saver,
    loader: Loader,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = _saved_file(tmp_path, suffix, saver)
    real_replace = Path.replace
    calls: list[int] = []

    def locked_twice(self: Path, target: Path) -> Path:
        calls.append(1)
        if len(calls) <= 2:
            raise PermissionError("locked")
        return real_replace(self, target)

    monkeypatch.setattr(Path, "replace", locked_twice)
    monkeypatch.setattr(f"{UTILS}.time.sleep", lambda _: None)
    saver(path, {"port": 2})
    assert len(calls) == 3
    assert loader(path)["port"] == 2
    assert list(tmp_path.iterdir()) == [path]


@FORMATS
def test_a_save_raises_if_the_file_stays_locked(
    tmp_path: Path,
    suffix: str,
    saver: Saver,
    loader: Loader,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = _saved_file(tmp_path, suffix, saver)

    def always_locked(self: Path, target: Path) -> Path:
        raise PermissionError("locked")

    monkeypatch.setattr(Path, "replace", always_locked)
    monkeypatch.setattr(f"{UTILS}.time.sleep", lambda _: None)
    with pytest.raises(PermissionError):
        saver(path, {"port": 2})
    monkeypatch.undo()
    assert loader(path) == {"name": "old", "port": 1}
    assert list(tmp_path.iterdir()) == [path]


@FORMATS
def test_non_ascii_text_survives_a_round_trip(
    tmp_path: Path, suffix: str, saver: Saver, loader: Loader
) -> None:
    path = _saved_file(tmp_path, suffix, saver)
    saver(path, {"name": "café ✓"})
    assert loader(path)["name"] == "café ✓"


@pytest.mark.parametrize(
    "name, content, loader",
    [
        ("settings.json", '{"name": "café ✓"}', load_json),
        ("settings.toml", 'name = "café ✓"\n', load_toml),
    ],
    ids=["json", "toml"],
)
def test_a_utf8_file_is_read_correctly(
    tmp_path: Path, name: str, content: str, loader: Loader
) -> None:
    path = tmp_path / name
    path.write_bytes(content.encode("utf-8"))
    assert loader(path)["name"] == "café ✓"


def test_json_is_saved_readable(tmp_path: Path) -> None:
    path = _saved_file(tmp_path, ".json", save_json)
    save_json(path, {"name": "café ✓", "section": {"port": 2}})
    expected = {"name": "café ✓", "port": 1, "section": {"port": 2}}
    assert path.read_text(encoding="utf-8") == json.dumps(
        expected, indent=2, ensure_ascii=False
    )


@pytest.mark.parametrize("empty", [False, True], ids=["missing", "empty"])
@pytest.mark.parametrize(
    "name, loader",
    [("settings.json", load_json), ("settings.toml", load_toml)],
    ids=["json", "toml"],
)
def test_a_missing_or_empty_file_loads_as_empty(
    tmp_path: Path,
    name: str,
    loader: Loader,
    empty: bool,
    caplog: pytest.LogCaptureFixture,
) -> None:
    path = tmp_path / name
    if empty:
        path.touch()
    with caplog.at_level(logging.WARNING):
        assert loader(path) == {}
    assert "does not exist or is empty" in caplog.text


@FORMATS
def test_a_save_through_a_symlink_keeps_the_link(
    tmp_path: Path, suffix: str, saver: Saver, loader: Loader
) -> None:
    (tmp_path / "real").mkdir()
    target = _saved_file(tmp_path / "real", suffix, saver)
    link = tmp_path / f"link{suffix}"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("creating a symlink needs privileges on Windows")
    saver(link, {"port": 2})
    assert link.is_symlink()
    assert loader(target)["port"] == 2
    assert list(target.parent.iterdir()) == [target]


@FORMATS
def test_a_read_only_file_is_not_saved(
    tmp_path: Path, suffix: str, saver: Saver, loader: Loader
) -> None:
    path = _saved_file(tmp_path, suffix, saver)
    path.chmod(0o444)
    try:
        if os.access(path, os.W_OK):
            pytest.skip("this user can write a read-only file")
        with pytest.raises(PermissionError):
            saver(path, {"port": 2})
        assert loader(path) == {"name": "old", "port": 1}
        assert list(tmp_path.iterdir()) == [path]
    finally:
        path.chmod(0o644)  # such that windows can remove it


@pytest.mark.parametrize("permitted", [True, False])
@FORMATS
def test_a_save_keeps_owner_and_group_if_permitted(
    tmp_path: Path,
    suffix: str,
    saver: Saver,
    loader: Loader,
    permitted: bool,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    path = _saved_file(tmp_path, suffix, saver)
    status = path.stat()
    calls: list[dict[str, int]] = []

    def chown(_: Path, **kwargs: int) -> None:
        calls.append(kwargs)
        if not permitted:
            raise PermissionError("not permitted")

    # simulated: windows has no chown, and giving away a file needs root
    monkeypatch.setattr(f"{UTILS}.sys", SimpleNamespace(platform="linux"))
    monkeypatch.setattr(f"{UTILS}.shutil.chown", chown)
    saver(path, {"port": 2})
    assert calls == [{"user": status.st_uid}, {"group": status.st_gid}]
    assert ("changes its owner and group" in caplog.text) is not permitted
    assert loader(path)["port"] == 2
