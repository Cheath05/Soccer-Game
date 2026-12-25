"""The game's YAML read quickly, or found already read (defs/reading.py), says the same."""

import shutil
from pathlib import Path

import pytest
import yaml

from footsim.core.paths import config_dir
from footsim.defs import reading
from footsim.defs.reading import read_ahead, read_yaml


def test_every_file_says_what_the_plain_parser_says() -> None:
    files = sorted(config_dir().rglob("*.yaml"))
    assert len(files) > 100
    for path in files:
        slowly = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.SafeLoader)
        assert repr(read_yaml(path)) == repr(slowly), path


def test_read_ahead_is_the_same_and_only_of_that_text(tmp_path: Path,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "data"
    shutil.copytree(config_dir() / "europe", root / "config")
    before = {path: read_yaml(path) for path in root.rglob("*.yaml")}
    assert read_ahead(root) == len(before)
    monkeypatch.setattr(reading, "ALREADY", root / "already-read.pickle")
    with monkeypatch.context() as no_parser:
        no_parser.setattr(reading.yaml, "load", None)  # not read again
        for path, said in before.items():
            assert repr(read_yaml(path)) == repr(said)
            assert read_yaml(path) is not read_yaml(path)  # each caller's own
    changed = root / "config" / "settings.yaml"
    changed.write_text("a: 1\n", encoding="utf-8")
    assert read_yaml(changed) == {"a": 1}
