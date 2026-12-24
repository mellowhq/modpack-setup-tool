"""画面（QML）とロジックのつなぎ役"""
import os
import re
import shutil
import subprocess
import sys
import threading
import traceback
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import (Property, QAbstractListModel, QDate, QEvent, QLocale, QModelIndex, QObject, Qt, QTimer, QUrl,
                            Signal, Slot)
from PySide6.QtGui import QDesktopServices, QFontDatabase, QGuiApplication
from PySide6.QtWidgets import QApplication, QFileDialog

import core
import i18n
import install
import modinfo
import net
import updater
from i18n import t
from version import VERSION

COVER_MODS = 24


def log_path():
    path = core.data_dir() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path / "install.log"


def write_log(text):
    try:
        with open(log_path(), "a", encoding="utf-8") as f:
            f.write(text + "\n")
    except OSError:
        pass


def open_path(path):
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def open_launcher():
    if sys.platform != "win32":
        return False
    for key in ("ProgramFiles(x86)", "ProgramFiles"):
        base = os.environ.get(key)
        exe = Path(base) / "Minecraft Launcher" / "MinecraftLauncher.exe" if base else None
        if exe and exe.is_file():
            subprocess.Popen([str(exe)], close_fds=True)
            return True
    try:
        os.startfile("shell:AppsFolder\\Microsoft.4297127D64EC6_8wekyb3d8bbwe!Minecraft")
        return True
    except OSError:
        return False


def system_language():
    for tag in QLocale.system().uiLanguages():
        return i18n.match(tag)
    return "en"


def first_font(names):
    families = set(QFontDatabase.families())
    return next((n for n in names if n in families), names[0])


def folder_size(path):
    total = 0
    for root, _, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


def size_text(size):
    if size >= 1024 ** 3:
        return f"{size / 1024 ** 3:.1f}\u00a0GB"
    return f"{max(1, round(size / 1024 ** 2))}\u00a0MB" if size else "0\u00a0MB"


class LogModel(QAbstractListModel):
    """ログの行。role は no（行番号）、line_（文章）、level（0 ふつう / 1 警告 / 2 エラー）"""
    ROLES = {Qt.ItemDataRole.UserRole + 1: b"no", Qt.ItemDataRole.UserRole + 2: b"line_", Qt.ItemDataRole.UserRole + 3: b"level"}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []

    def roleNames(self):
        return self.ROLES

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self.rows) or role not in self.ROLES:
            return None
        return self.rows[index.row()][role - Qt.ItemDataRole.UserRole - 1]

    def replace(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()


class Backend(QObject):
    stringsChanged = Signal()
    cfgChanged = Signal()
    infoChanged = Signal()
    packsChanged = Signal()
    orderChanged = Signal()
    draftChanged = Signal()
    phaseChanged = Signal()
    progressChanged = Signal()
    resultChanged = Signal()
    detailChanged = Signal()
    updateChanged = Signal()
    logChanged = Signal()
    sharesChanged = Signal()
    darkChanged = Signal()
    workingChanged = Signal()

    modDone = Signal(str)
    toast = Signal(str, str)
    dialogAsked = Signal("QVariantMap")
    guideAsked = Signal(str, bool)
    goTo = Signal(str)

    _finished = Signal(object, object)
    _step = Signal(float, str)
    _update_step = Signal(int)

    def __init__(self, settings=None, parent=None):
        super().__init__(parent)
        self.settings = settings or core.Settings()
        self.window = None
        self._dialogs = {}
        self._covers = {}
        self._pack = None
        self._draft = {}
        self._launcher = None
        self._game = None
        self._phase = "empty"
        self._progress = 0.0
        self._progress_text = ""
        self._result = {}
        self._detail_id = ""
        self._detail = {}
        self._shares = []
        self._update = {"state": "idle", "version": "", "percent": 0, "text": "", "bad": False}
        self._update_found = None
        self._storage = ""
        self._detected = None
        self._start_scale = self.settings["scale"]
        self._start_renderer = self.settings["renderer"]
        self.cancel = threading.Event()
        self.log = LogModel(self)
        self._log = {"kind": "game", "pack": "", "only": False, "query": "", "path": "", "empty": "", "count": 0}
        self._log_lines, self._log_text = [], ""
        self._finished.connect(self._on_finished, Qt.ConnectionType.QueuedConnection)
        self._step.connect(self._on_step, Qt.ConnectionType.QueuedConnection)
        self._update_step.connect(self._on_update_step, Qt.ConnectionType.QueuedConnection)
        i18n.set_language(self._language())
        QGuiApplication.styleHints().colorSchemeChanged.connect(lambda _: self.darkChanged.emit())

    # ------------------------------------------------------------ 裏での作業

    def run(self, work, done=None):
        """work を裏で動かし、終わったら done(結果) を画面側で呼ぶ。失敗したら結果は例外になる"""
        def body():
            try:
                value = work()
            except Exception as error:
                if not isinstance(error, (core.PackError, net.Cancelled)):
                    write_log(traceback.format_exc())
                value = error
            try:
                self._finished.emit(done, value)
            except RuntimeError:
                pass  # アプリを閉じたあと
        threading.Thread(target=body, daemon=True).start()

    def _on_finished(self, done, value):
        if done:
            done(value)

    def ask(self, title, text, actions, answer):
        """actions は (キー, 文字, 種類) の並び。閉じたときは answer("")"""
        key = str(len(self._dialogs) + 1)
        self._dialogs[key] = answer
        self.dialogAsked.emit({"id": key, "title": title, "text": text,
                               "actions": [{"key": k, "label": label, "kind": kind} for k, label, kind in actions]})

    @Slot(str, str)
    def answer(self, dialog_id, key):
        callback = self._dialogs.get(dialog_id)
        self._dialogs[dialog_id] = None
        if callback:
            callback(key)

    def tell(self, title, text):
        self.ask(title, text, [("ok", t("close"), "primary")], lambda key: None)

    # ------------------------------------------------------------ 言語・設定

    def _language(self):
        code = self.settings["language"]
        return system_language() if code == "auto" else code

    @Property("QVariantMap", notify=stringsChanged)
    def strings(self):
        return i18n.strings()

    @Property(str, notify=stringsChanged)
    def language(self):
        return i18n.current()

    @Property(str, notify=stringsChanged)
    def uiFont(self):
        """同梱の LINE Seed JP は日本語と英数字用。韓国語・中国語は Windows の書体を使う"""
        wanted = {"ko": ("Malgun Gothic", "Noto Sans CJK KR"), "zh-Hans": ("Microsoft YaHei UI", "Microsoft YaHei", "Noto Sans CJK SC"),
                  "zh-Hant": ("Microsoft JhengHei UI", "Microsoft JhengHei", "Noto Sans CJK TC")}.get(i18n.current(), ("LINE Seed JP",))
        return first_font(wanted)

    @Property(str, constant=True)
    def monoFont(self):
        return first_font(("Cascadia Mono", "Consolas", "Noto Sans Mono", "DejaVu Sans Mono"))

    @Property("QVariantList", constant=True)
    def languages(self):
        return [{"key": code, "label": name} for code, name in i18n.LANGUAGES]

    @Property("QVariantMap", notify=cfgChanged)
    def cfg(self):
        return {k: v for k, v in self.settings.data.items() if k not in ("installed", "window")}

    @Property(bool, notify=darkChanged)
    def dark(self):
        theme = self.settings["theme"]
        if theme == "system":
            return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        return theme == "dark"

    @Property("QVariantMap", notify=infoChanged)
    def info(self):
        s = self.settings
        found = self.launcher_dir()
        base = s["instances_dir"] or (str(core.default_instances_dir(found)) if found else "")
        total = install.total_ram_mb()
        return {
            "version": VERSION, "launcher": str(found) if found else "", "instances": base,
            "launcherAuto": not core.valid_launcher_dir(s["launcher_dir"]), "instancesAuto": not s["instances_dir"],
            "ram": round(total / 1024), "memoryMax": self.memory_max(), "storage": self._storage,
            "needsRestart": s["scale"] != self._start_scale or s["renderer"] != self._start_renderer,
            "downloads": str(core.downloads_dir()), "lastCheck": self.when(s["last_check"]) if s["last_check"] else "",
        }

    @staticmethod
    def memory_max():
        return max(2, min(16, int(install.total_ram_mb() * 0.75 / 1024)))

    @Slot(str, "QVariant")
    def set(self, key, value):
        if key not in core.DEFAULTS or key in ("installed", "window"):
            return
        default = core.DEFAULTS[key]
        if isinstance(default, bool):
            value = bool(value)
        elif isinstance(default, int):
            value = int(value)
        if key in core.CHOICES and value not in core.CHOICES[key]:
            return
        if self.settings[key] == value:
            return
        self.settings[key] = value
        self.settings.save()
        self.cfgChanged.emit()
        if key == "language":
            self.apply_language()
        elif key == "theme":
            self.apply_theme()
        elif key == "library_sort":
            self.orderChanged.emit()
        elif key == "scan_downloads":
            self.findShares()
        if key in ("scale", "renderer", "launcher_dir", "instances_dir"):
            self.infoChanged.emit()

    def apply_language(self):
        i18n.set_language(self._language())
        for signal in (self.stringsChanged, self.packsChanged, self.infoChanged, self.sharesChanged):
            signal.emit()
        if self._detail_id:
            self._refresh_detail()
        self.loadLog()
        if self._update["state"] in ("idle", "none", "error"):
            self._set_update("idle")

    def apply_theme(self):
        scheme = {"light": Qt.ColorScheme.Light, "dark": Qt.ColorScheme.Dark}.get(self.settings["theme"], Qt.ColorScheme.Unknown)
        QGuiApplication.styleHints().setColorScheme(scheme)
        self.darkChanged.emit()

    @Slot(str)
    def paintTitleBar(self, color):
        """Windows 11 では、タイトルバーも画面と同じ色にする（それより前の Windows では何も起きない）"""
        if sys.platform != "win32" or not self.window:
            return
        try:
            import ctypes
            value = int(color.lstrip("#")[-6:], 16)
            ref = ctypes.c_int((value & 0xFF) << 16 | (value & 0xFF00) | value >> 16)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(int(self.window.winId())), 35, ctypes.byref(ref), 4)
        except (OSError, AttributeError, ValueError):
            pass

    @Slot()
    def resetSettings(self):
        def go(key):
            if key == "yes":
                self.settings.reset()
                self.cfgChanged.emit()
                self.apply_language()
                self.apply_theme()
                self.orderChanged.emit()
                self.infoChanged.emit()
                self.toast.emit(t("settings_reset_done"), "ok")
        self.ask(t("settings_reset"), t("settings_reset_ask"), [("", t("cancel"), "plain"), ("yes", t("settings_reset_yes"), "primary")], go)

    @Slot()
    def restart(self):
        if self.working:
            self.toast.emit(t("busy_wait"), "bad")
            return
        args = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(Path(__file__).with_name("app.py"))]
        env = {k: v for k, v in os.environ.items() if not k.startswith(("QT_SCALE", "QT_QUICK_BACKEND", "_PYI", "_MEI"))}
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        subprocess.Popen(args, env=env, close_fds=True)
        QTimer.singleShot(100, self.quit)

    def quit(self):
        if self.window:
            self.window.close()
        QApplication.quit()

    # ------------------------------------------------------------ 場所

    def launcher_dir(self):
        saved = self.settings["launcher_dir"]
        if core.valid_launcher_dir(saved):
            return Path(saved)
        if not core.valid_launcher_dir(self._detected):
            self._detected = core.detect_launcher_dir()
        return self._detected

    def pick(self, title, folder=True, start="", name_filter=""):
        dialog = QFileDialog()
        dialog.setWindowTitle(title)
        if start:
            dialog.setDirectory(str(start))
        if folder:
            dialog.setFileMode(QFileDialog.FileMode.Directory)
            dialog.setOption(QFileDialog.Option.ShowDirsOnly)
        else:
            dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
            dialog.setNameFilters([name_filter, "* (*)"])
        dialog.winId()
        if self.window and dialog.windowHandle():
            dialog.windowHandle().setTransientParent(self.window)
        if dialog.exec() and dialog.selectedFiles():
            return dialog.selectedFiles()[0]
        return ""

    @Slot(result=bool)
    def pickLauncher(self):
        path = self.pick(t("pick_launcher"), start=self.launcher_dir() or "")
        if not path:
            return False
        if not core.valid_launcher_dir(path):
            self.tell(t("bad_launcher_title"), t("bad_launcher_text"))
            return False
        self.set("launcher_dir", str(Path(path)))
        if self._pack:
            self._launcher = Path(path)
            if not self.settings["instances_dir"] and not self.settings.record(self._pack.id):
                self._game = core.default_instances_dir(self._launcher) / self._pack.folder_name
            self._refresh_draft_paths()
        return True

    @Slot()
    def autoLauncher(self):
        self._detected = core.detect_launcher_dir()
        if not self._detected:
            self.tell(t("launcher_not_found"), t("launcher_not_found_text"))
            return
        self.set("launcher_dir", "")
        self.infoChanged.emit()
        self.toast.emit(t("launcher_found"), "ok")

    @Slot()
    def pickInstances(self):
        path = self.pick(t("pick_instances"), start=self.settings["instances_dir"])
        if path:
            self.set("instances_dir", str(Path(path)))

    @Slot(str)
    def open(self, what):
        log = self._log["path"]
        target = {"data": core.data_dir(), "log": Path(log).parent if log else core.data_dir() / "logs",
                  "result": Path(self._result.get("folder") or core.data_dir())}.get(what)
        if target and target.is_dir():
            open_path(target)
        else:
            self.toast.emit(t("folder_missing"), "bad")

    @Slot(str, str)
    def openFolderOf(self, pack_id, what):
        record = self.settings.record(pack_id) or {}
        folder = Path(record.get("game_dir") or "") / {"mods": "mods", "shots": "screenshots", "saves": "saves"}.get(what, "")
        if record.get("game_dir") and folder.is_dir():
            open_path(folder)
        else:
            self.toast.emit(t("folder_missing"), "bad")

    @Slot(str)
    def openUrl(self, url):
        if url.startswith("https://"):
            QDesktopServices.openUrl(QUrl(url))

    # ------------------------------------------------------------ ライブラリ

    def when(self, stamp):
        """「2026-12-24 21:30」を、今日・昨日・3日前のような書き方にする"""
        try:
            at = datetime.strptime(stamp, "%Y-%m-%d %H:%M")
        except (TypeError, ValueError):
            return ""
        days = (datetime.now().date() - at.date()).days
        if days <= 0:
            return t("d_today", time=at.strftime("%H:%M"))
        if days == 1:
            return t("d_yesterday", time=at.strftime("%H:%M"))
        if days < 7:
            return t("d_days", n=days)
        locale = QLocale({"zh-Hans": "zh_CN", "zh-Hant": "zh_TW"}.get(i18n.current(), i18n.current()))
        return locale.toString(QDate(at.year, at.month, at.day), QLocale.FormatType.ShortFormat)

    @staticmethod
    def slim(info):
        return {"file": info["file"], "name": info["name"], "version": info["version"], "text": info["text"],
                "icon": modinfo.icon_url(info), "letter": info["letter"], "tint": info["tint"] or []}

    def _view(self, record):
        cover = self._covers.get(record["id"], {})
        profile = core.get_profile(record.get("launcher_dir", ""), record.get("profile", ""))
        played = record.get("last_played")
        return {
            "id": record["id"], "name": record.get("name", ""), "mc": record.get("minecraft", ""),
            "loader": record.get("loader", ""), "missing": profile is None, "played": bool(played),
            "when": t("played_at", when=self.when(played)) if played else t("installed_at", when=self.when(record.get("installed_at"))),
            "count": cover.get("count", -1), "tint": cover.get("tint") or [], "mods": cover.get("cover", []),
        }

    @Property("QVariantMap", notify=packsChanged)
    def packs(self):
        return {r["id"]: self._view(r) for r in self.settings["installed"]}

    @Property("QStringList", notify=orderChanged)
    def order(self):
        records = list(self.settings["installed"])
        sort = self.settings["library_sort"]
        if sort == "name":
            records.sort(key=lambda r: r.get("name", "").lower())
        elif sort == "installed":
            records.sort(key=lambda r: r.get("installed_at") or "", reverse=True)
        else:
            records.sort(key=lambda r: (max(r.get("last_played") or "", r.get("installed_at") or ""), bool(r.get("last_played"))), reverse=True)
        return [r["id"] for r in records]

    def scan_covers(self, only=None):
        """MOD の絵を裏で読んで、読めたものから画面に出す"""
        for record in self.settings["installed"]:
            if only and record["id"] != only:
                continue
            folder = Path(record.get("game_dir") or "") / "mods"

            def work(folder=folder):
                return modinfo.read_all(core._jars(folder))

            def done(infos, pack_id=record["id"]):
                if isinstance(infos, Exception):
                    infos = []
                self._keep_cover(pack_id, infos)
            self.run(work, done)

    def _keep_cover(self, pack_id, infos):
        self._covers[pack_id] = {
            "count": len(infos), "tint": modinfo.blend_tint([i["tint"] for i in infos]),
            "cover": [self.slim(i) for i in modinfo.arrange(infos)[:COVER_MODS]],
            "all": [self.slim(i) for i in sorted(infos, key=lambda i: i["name"].lower())],
        }
        self.packsChanged.emit()
        if self._detail_id == pack_id:
            self._refresh_detail()

    @Slot(str)
    def openPack(self, pack_id):
        self._detail_id = pack_id
        self._refresh_detail()
        if pack_id:
            self.scan_covers(pack_id)

    def _refresh_detail(self):
        record = self.settings.record(self._detail_id)
        if record:
            profile = core.get_profile(record.get("launcher_dir", ""), record.get("profile", ""))
            self._detail = {**self._view(record), "all": self._covers.get(record["id"], {}).get("all", []),
                            "memory": round(core.memory_of(profile) / 1024), "folder": record.get("game_dir", "")}
        else:
            self._detail = {}
        self.detailChanged.emit()

    @Property("QVariantMap", notify=detailChanged)
    def detail(self):
        return self._detail

    @Slot(str, int)
    def setPackMemory(self, pack_id, gb):
        record = self.settings.record(pack_id)
        if not record:
            return

        def work():
            if core.launcher_running():
                return "running"
            core.set_memory(record["launcher_dir"], record["profile"], gb * 1024)
            return "ok"

        def done(value):
            if value == "ok":
                self.toast.emit(t("memory_saved", n=gb), "ok")
            elif value == "running":
                self.tell(t("launcher_open_title"), t("launcher_open_edit"))
            else:
                self.tell(t("failed_title"), str(value))
            if self._detail_id == pack_id:
                self._refresh_detail()
        self.run(work, done)

    @Slot(str)
    def play(self, pack_id):
        """起動構成を一覧の一番上にしてから、Minecraft Launcher を開く"""
        record = self.settings.record(pack_id)
        if not record:
            return

        def work():
            running = core.launcher_running()
            if not running:
                core.touch_profile(record["launcher_dir"], record["profile"])
            return running, open_launcher()

        def done(value):
            if isinstance(value, Exception):
                self.tell(t("play_failed"), str(value))
                self.packsChanged.emit()
                return
            running, opened = value
            self.settings.put_record({**record, "last_played": datetime.now().strftime("%Y-%m-%d %H:%M")})
            self.packsChanged.emit()
            self.orderChanged.emit()
            if self._detail_id == pack_id:
                self._refresh_detail()
            if not opened:
                self.tell(t("launcher_wont_open"), t("launcher_wont_open_text", name=record["name"]))
                return
            if self.settings["play_guide"] or running:
                self.guideAsked.emit(record["name"], running)
            after = self.settings["after_play"]
            if self.working or running or self.settings["play_guide"]:
                return  # 案内を出しているあいだは、窓を残しておく
            self.after_play(after)
        self.run(work, done)

    @Slot()
    def guideClosed(self):
        if not self.working:
            self.after_play(self.settings["after_play"])

    def after_play(self, after):
        if after == "minimize" and self.window:
            self.window.showMinimized()
        elif after == "close":
            QTimer.singleShot(600, self.quit)

    @Slot(str)
    def removePack(self, pack_id):
        record = self.settings.record(pack_id)
        if not record:
            return

        def work():
            if core.launcher_running():
                return "running"
            if core.has_profile(record.get("launcher_dir", ""), record.get("profile", "")):
                core.remove_profile(record["launcher_dir"], record["profile"])
            return "ok"

        def done(value):
            if value == "running":
                self.tell(t("launcher_open_title"), t("launcher_open_edit"))
            elif isinstance(value, Exception):
                self.tell(t("failed_title"), str(value))
            else:
                self.settings.drop_record(pack_id)
                self.goTo.emit("library")
                self.openPack("")
                self.orderChanged.emit()
                self.packsChanged.emit()
                self.toast.emit(t("removed_done", name=record["name"]), "ok")

        self.ask(t("remove_title"), t("remove_text", name=record["name"]),
                 [("", t("cancel"), "plain"), ("yes", t("remove_yes"), "danger")],
                 lambda key: self.run(work, done) if key == "yes" else None)

    # ------------------------------------------------------------ 共有を読み込む

    @Property(str, notify=phaseChanged)
    def phase(self):
        return self._phase

    def set_phase(self, value):
        if self._phase != value:
            self._phase = value
            self.phaseChanged.emit()
            self.workingChanged.emit()

    @Property(bool, notify=workingChanged)
    def working(self):
        return self._phase == "working"

    @Property("QVariantMap", notify=draftChanged)
    def draft(self):
        return self._draft

    @Property("QVariantList", notify=sharesChanged)
    def shares(self):
        return [{"path": str(p), "name": p.name, "info": f"{size_text(size)} · {self.when(stamp)}"} for p, size, stamp in self._shares]

    @Slot()
    def findShares(self):
        if not self.settings["scan_downloads"]:
            self._shares = []
            self.sharesChanged.emit()
            return

        def work():
            found = core.find_shares(core.downloads_dir())
            return [(p, p.stat().st_size, datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")) for p in found]

        def done(value):
            self._shares = [] if isinstance(value, Exception) else value
            self.sharesChanged.emit()
        self.run(work, done)

    @Slot()
    def pickFolder(self):
        path = self.pick(t("pick_share_folder"))
        if path:
            self.load(path)

    @Slot()
    def pickZip(self):
        path = self.pick(t("pick_share_zip"), folder=False, start=core.downloads_dir(), name_filter=t("share_files") + " (*.zip *.mrpack)")
        if path:
            self.load(path)

    @Slot(str)
    def load(self, path):
        if self._phase in ("reading", "working"):
            self.toast.emit(t("busy_wait"), "bad")
            return
        if path.startswith("file:"):
            path = QUrl(path).toLocalFile()
        self.goTo.emit("add")
        self.set_phase("reading")

        def work():
            pack = core.load_pack(path)
            infos = {p.name: modinfo.read(p) for p in pack.local_mods}
            infos.update({m.file: modinfo.blank(m.file) for m in pack.remote_mods})
            modinfo.save_cache()
            return pack, list(infos.values())

        def done(value):
            if isinstance(value, Exception):
                self.set_phase("ready" if self._pack else "empty")
                self.tell(t("load_failed"), str(value) if isinstance(value, core.PackError) else t("e_unknown", text=type(value).__name__))
                return
            self._loaded(*value)
        self.run(work, done)

    def _loaded(self, pack, infos):
        if self._pack:
            self._pack.cleanup()
        self._pack = pack
        s = self.settings
        record = s.record(pack.id)
        self._launcher = self.launcher_dir()
        base = Path(s["instances_dir"]) if s["instances_dir"] else None
        if record and record.get("game_dir"):
            self._game = Path(record["game_dir"])
        elif self._launcher:
            self._game = (base or core.default_instances_dir(self._launcher)) / pack.folder_name
        else:
            self._game = None
        facts = [f"Minecraft {pack.minecraft}", pack.loader_label]
        extra = [x for x in (t("pack_version", v=pack.pack_version) if pack.pack_version else "",
                             t("pack_author", name=pack.author) if pack.author else "",
                             size_text(pack.local_bytes) if pack.local_mods else "") if x]
        memory = round(install.default_memory(pack, s["memory_mb"]) / 1024)
        if record:
            current = core.memory_of(core.get_profile(record.get("launcher_dir", ""), record.get("profile", "")))
            memory = round(current / 1024) or memory
        self._draft = {
            "name": pack.name, "facts": facts, "extra": extra, "notes": pack.notes, "count": pack.mod_count,
            "update": bool(record), "tint": modinfo.blend_tint([i["tint"] for i in infos]) or [],
            "mods": [self.slim(i) for i in modinfo.arrange(infos)],
            "memory": max(2, min(self.memory_max(), memory)), "server": pack.server_address,
            "addServer": bool(pack.server_address) and s["add_server"],
        }
        self._refresh_draft_paths()
        self.set_phase("ready")

    def _refresh_draft_paths(self):
        self._draft = {**self._draft, "launcher": str(self._launcher or ""), "game": str(self._game or ""),
                       "canStart": bool(self._launcher and self._game)}
        self.draftChanged.emit()

    @Slot()
    def pickGame(self):
        path = self.pick(t("pick_instances"), start=self._game.parent if self._game and self._game.parent.is_dir() else "")
        if path and self._pack:
            chosen = Path(path)
            self._game = chosen if chosen.name == self._pack.folder_name else chosen / self._pack.folder_name
            self._refresh_draft_paths()

    @Slot(int, bool)
    def start(self, memory_gb, add_server):
        if not self._pack or self.working:
            return

        def begin():
            self._install(memory_gb, add_server)

        def checked(running):
            if running is True:
                self.ask(t("launcher_open_title"), t("launcher_open_text"),
                         [("", t("cancel"), "plain"), ("force", t("continue_anyway"), "plain"), ("again", t("closed_it"), "primary")],
                         lambda key: {"force": begin, "again": lambda: self.start(memory_gb, add_server)}.get(key, lambda: None)())
            else:
                begin()
        self.run(core.launcher_running, checked)

    def game_code(self):
        choice = self.settings["game_language"]
        if choice == "keep":
            return ""
        return i18n.GAME_CODES.get(i18n.current(), "en_us") if choice == "app" else choice

    def _install(self, memory_gb, add_server):
        pack, s = self._pack, self.settings
        opt = install.Options(self._launcher, self._game, memory_gb * 1024, add_server, self.game_code(), s["keep_old"], s["parallel"])
        self.cancel = threading.Event()
        cancel = self.cancel
        self._progress, self._progress_text = 0.0, t("p_prepare")
        self.progressChanged.emit()
        self.set_phase("working")
        write_log(f"--- {datetime.now():%Y-%m-%d %H:%M:%S} {pack.name} / {pack.minecraft} / {pack.loader} {pack.loader_version} / v{VERSION} ---")

        def work():
            return install.run_install(pack, opt, self._step.emit, cancel, write_log, self.modDone.emit)

        def done(value):
            if isinstance(value, Exception):
                if isinstance(value, net.Cancelled):
                    title, text = t("cancelled_title"), t("cancelled_text")
                else:
                    title = t("install_failed")
                    text = str(value) if isinstance(value, core.PackError) else t("e_unknown", text=f"{type(value).__name__}: {value}")
                    write_log(text)
                self._result = {"ok": False, "title": title, "text": text}
                self.resultChanged.emit()
                self.set_phase("failed")
            else:
                self._installed(pack, opt, value)
            self.nudge()
        self.run(work, done)

    def _installed(self, pack, opt, result):
        old = self.settings.record(pack.id) or {}
        self.settings.put_record({
            **old, "id": pack.id, "name": pack.name, "minecraft": pack.minecraft, "loader": pack.loader_label,
            "game_dir": str(result.game_dir), "launcher_dir": str(opt.launcher_dir), "profile": core.profile_key(pack.id),
            "installed_at": datetime.now().strftime("%Y-%m-%d %H:%M")})
        fresh = result.copied + result.downloaded
        facts = [t("r_placed", n=fresh) if fresh else t("r_same")]
        if result.removed:
            facts.append(t("r_removed_kept" if opt.keep_old else "r_removed", n=result.removed))
        if result.server_added:
            facts.append(t("r_server", address=pack.server_address))
        if result.extra:
            facts.append(t("r_extra", n=result.extra))
        self._result = {"ok": True, "id": pack.id, "name": pack.name, "facts": facts, "folder": str(result.game_dir)}
        self.resultChanged.emit()
        self.set_phase("done")
        self.scan_covers(pack.id)
        self.packsChanged.emit()
        self.orderChanged.emit()
        if pack.remote_mods:  # ダウンロードした MOD は、ここで初めて絵が分かる
            names = [m["file"] for m in self._draft["mods"]]

            def show_art(infos):
                if self._pack is pack and not isinstance(infos, Exception):
                    self._draft = {**self._draft, "mods": [self.slim(i) for i in infos], "tint": modinfo.blend_tint([i["tint"] for i in infos]) or []}
                    self.draftChanged.emit()
            self.run(lambda: modinfo.read_all([result.game_dir / "mods" / name for name in names]), show_art)

    @Property("QVariantMap", notify=resultChanged)
    def result(self):
        return self._result

    @Property(float, notify=progressChanged)
    def progress(self):
        return self._progress

    @Property(str, notify=progressChanged)
    def progressText(self):
        return self._progress_text

    @Property(int, notify=progressChanged)
    def stage(self):
        """0 ローダー、1 MOD、2 設定、3 ランチャーへの追加"""
        return sum(self._progress >= edge for edge in (0.45, 0.90, 0.97))

    def _on_step(self, fraction, text):
        self._progress = max(self._progress, float(fraction))
        self._progress_text = t("cancelling") if self.cancel.is_set() else text
        self.progressChanged.emit()

    @Slot()
    def stop(self):
        self.cancel.set()
        self._progress_text = t("cancelling")
        self.progressChanged.emit()

    @Slot()
    def back(self):
        """失敗の画面から、確認の画面に戻る"""
        self.set_phase("ready" if self._pack else "empty")

    @Slot()
    def discard(self):
        if self.working:
            return
        if self._pack:
            self._pack.cleanup()
            self._pack = None
        self.set_phase("empty")
        self.findShares()

    def nudge(self):
        if self.settings["notify"] and self.window and not self.window.isActive():
            self.window.alert(0)

    # ------------------------------------------------------------ ログ

    @Property(QObject, constant=True)
    def logModel(self):
        return self.log

    @Property("QVariantMap", notify=logChanged)
    def logInfo(self):
        return self._log

    @Slot(str, "QVariant")
    def setLog(self, key, value):
        if key in self._log and self._log[key] != value:
            self._log[key] = value
            if key in ("only", "query"):
                self._filter_log()
            else:
                self.loadLog()

    @Slot()
    def loadLog(self):
        ids = self.order
        if self._log["pack"] not in ids:
            self._log["pack"] = ids[0] if ids else ""
        record = self.settings.record(self._log["pack"]) or {}
        launcher = record.get("launcher_dir") if core.valid_launcher_dir(record.get("launcher_dir")) else self.launcher_dir()
        kind = self._log["kind"]
        path = dict(core.log_sources(launcher, record.get("game_dir"))).get(kind)
        self._log["path"] = str(path or "")

        def work():
            text = core.read_tail(path) if path else None
            if text is None:
                return None
            return [(n, line[:2000], core.log_level(line)) for n, line in enumerate(text.rstrip("\n").split("\n"), 1)], text

        def done(value):
            if self._log["kind"] != kind or self._log["path"] != str(path or ""):
                return
            ok = value is not None and not isinstance(value, Exception)
            self._log_lines, self._log_text = value if ok else ([], "")
            self._log["empty"] = "" if ok else t(f"log_none_{kind}")
            self._filter_log()
        self.run(work, done)

    def _filter_log(self):
        rows = self._log_lines
        if self._log["only"] and rows:
            wanted = core.problems_only(self._log_text, self._log["kind"] == "launcher").split("\n")
            left = {}
            for line in wanted:
                left[line[:2000]] = left.get(line[:2000], 0) + 1
            kept = []
            for row in rows:
                if left.get(row[1], 0) > 0 and row[1].strip():
                    left[row[1]] -= 1
                    kept.append(row)
            rows = kept
        query = str(self._log["query"]).strip().lower()
        if query:
            rows = [r for r in rows if query in r[1].lower()]
        self.log.replace(rows)
        self._log["count"] = len(rows)
        if self._log_lines and not rows:
            self._log["empty"] = t("log_no_match" if query else "log_no_problem")
        elif rows:
            self._log["empty"] = ""
        self.logChanged.emit()

    @Slot(int, int)
    def copyLog(self, first, last):
        """first〜last 行目をコピーする。負の数なら、表示中のすべて"""
        rows = self.log.rows if first < 0 else self.log.rows[min(first, last):max(first, last) + 1]
        if not rows:
            return
        head = [f"Modpack Setup Tool v{VERSION}"]
        record = self.settings.record(self._log["pack"])
        if record and self._log["kind"] != "app":
            head.append(f"{record['name']} / Minecraft {record.get('minecraft', '')} / {record.get('loader', '')}")
        if self._log["path"]:
            head.append(re.sub(r"(?i)(\\Users\\|/home/|/Users/)[^\\/]+", r"\1…", self._log["path"]))
        QGuiApplication.clipboard().setText("\n".join(head) + "\n\n" + "\n".join(r[1] for r in rows))
        self.toast.emit(t("copied_lines", n=len(rows)), "ok")

    # ------------------------------------------------------------ データ

    @Slot()
    def measure(self):
        def work():
            base = core.data_dir()
            return sum(folder_size(base / name) for name in ("java", "tmp", "cache", "logs"))

        def done(value):
            self._storage = "" if isinstance(value, Exception) else size_text(value)
            self.infoChanged.emit()
        self.run(work, done)

    @Slot()
    def clean(self):
        if self._phase in ("reading", "working"):
            self.toast.emit(t("busy_wait"), "bad")
            return
        keep = self._pack.temp.name if self._pack and self._pack.temp else ""

        def work():
            base = core.data_dir()
            before = folder_size(base)
            for path in list((base / "tmp").glob("*")) if (base / "tmp").is_dir() else []:
                if path.name != keep:
                    shutil.rmtree(path, ignore_errors=True)
            shutil.rmtree(base / "java", ignore_errors=True)
            shutil.rmtree(base / "cache", ignore_errors=True)
            modinfo.forget_cache()
            return max(0, before - folder_size(base))

        def done(value):
            if not isinstance(value, Exception):
                self.toast.emit(t("cleaned", size=size_text(value)), "ok")
            self.scan_covers()
            self.measure()
        self.run(work, done)

    # ------------------------------------------------------------ 更新

    @Property("QVariantMap", notify=updateChanged)
    def update(self):
        return self._update

    def _set_update(self, state, text="", bad=False, percent=0):
        self._update = {"state": state, "version": self._update_found[0].lstrip("v") if self._update_found else "",
                        "percent": percent, "text": text, "bad": bad}
        self.updateChanged.emit()

    @Slot(bool)
    def checkUpdate(self, manual):
        if self._update["state"] in ("checking", "downloading", "installing"):
            return
        self._set_update("checking", t("u_checking") if manual else "")

        def done(value):
            if isinstance(value, Exception):
                self._set_update("error", t("u_failed") if manual else "", True)
                return
            self.settings["last_check"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            self.settings.save()
            self.infoChanged.emit()
            self._update_found = value
            if value:
                text = t("u_found", v=value[0].lstrip("v"))
                self._set_update("found", text)
                if not manual and getattr(sys, "frozen", False) and self._phase not in ("reading", "working"):
                    self.ask(text, t("s_version", v=VERSION), [("", t("later"), "plain"), ("yes", t("update_now"), "primary")],
                             lambda key: (self.goTo.emit("settings"), self.startUpdate()) if key == "yes" else None)
            else:
                self._set_update("none", t("u_latest") if manual else "")
        self.run(updater.check, done)

    @Slot()
    def startUpdate(self):
        if not self._update_found:
            return
        if self.working:
            self.toast.emit(t("busy_wait"), "bad")
            return
        if not getattr(sys, "frozen", False):
            self.toast.emit(t("u_dev"), "bad")
            return
        _, url, digest = self._update_found
        self._set_update("downloading", t("u_downloading"))

        def done(value):
            if isinstance(value, Exception):
                self._set_update("found", t("u_download_failed"), True)
                return
            self._set_update("installing", t("u_installing"), percent=100)

            def launch():
                try:
                    subprocess.Popen([str(value), "/SILENT"])
                except OSError as error:
                    self._set_update("found", str(error), True)
                    return
                self.quit()
            QTimer.singleShot(900, launch)
        self.run(lambda: updater.download(url, digest, self._update_step.emit), done)

    def _on_update_step(self, percent):
        if self._update["state"] == "downloading":
            self._set_update("downloading", t("u_downloading"), percent=max(0, percent))

    # ------------------------------------------------------------ 窓

    def attach(self, window):
        self.window = window
        saved = self.settings["window"]
        screen = QGuiApplication.primaryScreen().availableGeometry()
        if isinstance(saved, list) and len(saved) == 5 and all(isinstance(v, int) for v in saved):
            x, y, w, h, big = saved
            if any(s.availableGeometry().contains(x + 60, y + 20) for s in QGuiApplication.screens()):
                window.setGeometry(x, y, w, h)
            if big:
                window.setProperty("startMaximized", True)
        else:
            # 小さい画面でも、はみ出さずに真ん中へ（タイトルバーの分を残す）
            window.resize(max(window.minimumWidth(), min(window.width(), screen.width() - 40)),
                          max(window.minimumHeight(), min(window.height(), screen.height() - 60)))
            window.setPosition(screen.x() + max(0, (screen.width() - window.width()) // 2), screen.y() + max(30, (screen.height() - window.height()) // 2))
        window.installEventFilter(self)

    def eventFilter(self, obj, event):
        if obj is self.window and event.type() == QEvent.Type.Close:
            self.remember_window()
        return False

    def remember_window(self):
        w = self.window
        big = bool(w.windowStates() & Qt.WindowState.WindowMaximized)
        saved = self.settings["window"]
        if big and isinstance(saved, list) and len(saved) == 5:
            self.settings["window"] = saved[:4] + [1]
        else:
            self.settings["window"] = [w.x(), w.y(), w.width(), w.height(), int(big)]
        try:
            self.settings.save()
        except OSError:
            pass

    @Slot(result=bool)
    def mayClose(self):
        if not self.working or self.cancel.is_set():
            self.cancel.set()
            if self._pack and not self.working:
                self._pack.cleanup()
            return True

        def go(key):
            if key == "yes":
                self.cancel.set()
                self.quit()
        self.ask(t("closing_title"), t("closing_text"), [("yes", t("closing_yes"), "danger"), ("", t("closing_no"), "primary")], go)
        return False
