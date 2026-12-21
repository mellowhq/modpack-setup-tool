import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
sys.dont_write_bytecode = True

import pytest


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("MODPACKSETUP_HOME", str(tmp_path / "appdata"))
    return tmp_path
