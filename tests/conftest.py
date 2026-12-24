import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
sys.dont_write_bytecode = True

import pytest

import i18n
import modinfo


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("MODPACKSETUP_HOME", str(tmp_path / "appdata"))
    i18n.set_language("ja")
    modinfo.forget_cache()
    return tmp_path
