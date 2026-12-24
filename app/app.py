"""Modpack Setup Tool — 共有フォルダから、専用のプロファイルとMODを入れる"""
import os
import sys
import traceback
from pathlib import Path

import core

FONTS = ("LINESeedJP-Regular.ttf", "LINESeedJP-Bold.ttf", "LINESeedJP-ExtraBold.ttf")


def prepare(settings):
    """QApplication を作る前に決めておくこと"""
    if settings["scale"] != 100:
        os.environ.setdefault("QT_SCALE_FACTOR", str(settings["scale"] / 100))
    if settings["renderer"] == "software":
        os.environ.setdefault("QT_QUICK_BACKEND", "software")


def icon_provider():
    """線画のアイコンを、色と太さを指定して描く（image://icon/<色>/<太さ>/<パス>）"""
    from PySide6.QtCore import QByteArray, QUrl, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtQuick import QQuickImageProvider
    from PySide6.QtSvg import QSvgRenderer

    class Icons(QQuickImageProvider):
        def __init__(self):
            super().__init__(QQuickImageProvider.ImageType.Image)

        def requestImage(self, key, size, wanted):
            color, weight, path = QUrl.fromPercentEncoding(QByteArray(key.encode())).split("/", 2)
            alpha = int(color[:2], 16) / 255 if len(color) == 8 else 1
            paint = f'fill="#{color[-6:]}" fill-opacity="{alpha}"' if float(weight) == 0 else (
                f'fill="none" stroke="#{color[-6:]}" stroke-opacity="{alpha}" stroke-width="{weight}" '
                'stroke-linecap="round" stroke-linejoin="round"')
            svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{path}" {paint}/></svg>'
            side = max(8, wanted.width(), wanted.height()) if wanted.isValid() else 24
            image = QImage(side, side, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(Qt.GlobalColor.transparent)
            painter = QPainter(image)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            QSvgRenderer(QByteArray(svg.encode())).render(painter)
            painter.end()
            return image
    return Icons()


def build(settings, on_warning=None):
    """アプリと画面を組み立てて (app, engine, backend, window) を返す"""
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QFontDatabase, QIcon
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuick import QQuickWindow
    from PySide6.QtWidgets import QApplication

    from backend import Backend
    from i18n import base_dir

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Modpack Setup Tool")
    app.setQuitOnLastWindowClosed(True)
    QQuickWindow.setTextRenderType(QQuickWindow.TextRenderType.NativeTextRendering)
    for name in FONTS:
        QFontDatabase.addApplicationFont(str(base_dir() / "ui" / "fonts" / name))
    icon = base_dir() / "icon.ico"
    if icon.is_file():
        app.setWindowIcon(QIcon(str(icon)))

    backend = Backend(settings)
    backend.apply_theme()
    engine = QQmlApplicationEngine()
    engine.addImageProvider("icon", icon_provider())
    engine.warnings.connect(lambda items: [(on_warning or log_warning)(i.toString()) for i in items])
    engine.rootContext().setContextProperty("B", backend)
    engine.load(QUrl.fromLocalFile(str(base_dir() / "ui" / "Main.qml")))
    if not engine.rootObjects():
        raise RuntimeError("画面を読み込めませんでした")
    window = engine.rootObjects()[0]
    backend.attach(window)
    return app, engine, backend, window


def log_warning(text):
    from backend import write_log
    write_log("[ui] " + text)


def show(window):
    if window.property("startMaximized"):
        window.showMaximized()
    else:
        window.show()


def guard_graphics(settings, window):
    """グラフィックの初期化に失敗したら、ソフトウェア描画に切りかえて開き直す"""
    def failed(error, message):
        log_warning(f"scene graph: {message}")
        if settings["renderer"] != "software":
            settings["renderer"] = "software"
            settings.save()
            restart()

    def restart():
        import subprocess
        args = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, __file__]
        env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
        subprocess.Popen(args, env={**env, "PYINSTALLER_RESET_ENVIRONMENT": "1"}, close_fds=True)
        os._exit(0)
    window.sceneGraphError.connect(failed)


def selftest(settings, report):
    """組み立てた exe が動くかを確かめる（公開前の自動確認用）。
    全画面・全言語・両テーマを開いて写真を残し、警告が1つでも出たら 1 を返す"""
    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QFont, QFontInfo
    report = Path(report)
    problems = []
    app, engine, backend, window = build(settings, problems.append)
    show(window)
    steps = [("page", p) for p in ("add", "logs", "settings", "library")]
    steps += [("language", c) for c in ("en", "ko", "zh-Hans", "zh-Hant", "ja")] + [("page", "settings"), ("theme", "dark"), ("theme", "light")]
    state = {"n": 0, "fonts": {}}

    def shoot(name):
        image = window.grabWindow()
        if image.isNull() or image.width() < 400:
            problems.append(f"画面を写せませんでした: {name}")
        else:
            image.save(str(report.with_name(f"{report.stem}-{state['n']:02d}-{name}.png")))
        state["n"] += 1

    def tick(done=""):
        if done:
            shoot(done)
            state["fonts"][backend.language] = QFontInfo(QFont(backend.uiFont)).family()
        if not steps:
            app.exit(0)
            return
        kind, value = steps.pop(0)
        backend.goTo.emit(value) if kind == "page" else backend.set(kind, value)
        QTimer.singleShot(450, lambda: tick(value))
    QTimer.singleShot(1200, tick)
    app.exec()
    facts = f"{window.rendererInterface().graphicsApi().name} / " + ", ".join(f"{k}={v}" for k, v in state["fonts"].items())
    report.write_text("\n".join(problems + [facts]) if problems else f"ok {facts}", encoding="utf-8")
    return 1 if problems else 0


def main():
    settings = core.Settings()
    prepare(settings)
    if len(sys.argv) > 2 and sys.argv[1] == "--selftest":
        try:
            code = selftest(settings, sys.argv[2])
        except Exception:
            Path(sys.argv[2]).write_text(traceback.format_exc(), encoding="utf-8")
            code = 1
        os._exit(code)

    from PySide6.QtCore import QTimer
    from version import REPO
    app, engine, backend, window = build(settings)
    guard_graphics(settings, window)
    show(window)
    backend.scan_covers()
    backend.findShares()
    if settings["check_update"] and REPO:
        QTimer.singleShot(1500, lambda: backend.checkUpdate(False))
    if len(sys.argv) > 1 and Path(sys.argv[1]).exists():  # exe に zip を重ねて開いたとき
        QTimer.singleShot(400, lambda: backend.load(sys.argv[1]))
    code = app.exec()
    del engine
    sys.exit(code)


if __name__ == "__main__":
    main()
