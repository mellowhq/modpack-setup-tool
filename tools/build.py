"""exe を組み立てて、実際に開いて確かめる。GitHub の Actions と手元のどちらでも同じ手順になるように、ここにまとめる"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "ModpackSetup"
# 使っていない Qt の部品。入れておくとインストーラーが大きくなるだけなので外す
UNUSED_QML = ("QtQuick/Controls", "QtQuick/Dialogs", "QtQuick/VirtualKeyboard", "QtQuick/Pdf", "QtQuick/Particles", "QtQuick/Scene3D",
              "QtQuick/Scene2D", "QtQuick/Timeline", "QtQuick/NativeStyle", "QtQuick/LocalStorage", "QtQuick/tooling", "QtQuick/VectorImage",
              "QtQuick/Effects", "QtQuick/Shapes", "QtQuick/Templates", "QtTest", "QtWebSockets", "QtNetwork", "Qt")


def build():
    sep = os.pathsep
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed", "--name", NAME, "--icon", "app/icon.ico",
                    "--paths", "app", "--add-data", f"app/icon.ico{sep}.", "--add-data", f"app/ui{sep}ui",
                    "--add-data", f"app/lang{sep}lang", "app/app.py"], cwd=ROOT, check=True)
    folder = ROOT / "dist" / NAME
    for qml in folder.rglob("qml"):
        for name in UNUSED_QML:
            shutil.rmtree(qml / name, ignore_errors=True)
    for name in ("translations",):
        for path in list(folder.rglob(name)):
            if path.is_dir() and "PySide6" in str(path):
                shutil.rmtree(path, ignore_errors=True)
    return folder


def check(folder, out):
    """GPU を使う描き方と、互換の描き方の両方で開く"""
    exe = folder / (NAME + (".exe" if sys.platform == "win32" else ""))
    for mode in ("auto", "software"):
        env = {**os.environ, "MODPACKSETUP_HOME": tempfile.mkdtemp()}
        if mode == "software":
            env["QT_QUICK_BACKEND"] = "software"
        report = Path(out) / f"{mode}.txt"
        code = subprocess.run([str(exe), "--selftest", str(report)], env=env, timeout=180).returncode
        text = report.read_text(encoding="utf-8") if report.is_file() else "(結果なし)"
        print(f"[{mode}] {code} {text}")
        if code or not text.startswith("ok"):
            raise SystemExit(1)


if __name__ == "__main__":
    out = ROOT / "out" / "check"
    out.mkdir(parents=True, exist_ok=True)
    folder = build()
    size = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
    print(f"size: {size / 1024 / 1024:.0f} MB")
    check(folder, out)
