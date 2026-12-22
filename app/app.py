"""Modpack Setup Tool — 共有フォルダから、専用のプロファイルとMODを入れる"""
import os
import subprocess
import sys
import threading
import traceback
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QRect, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFontMetrics, QIcon, QPainter, QPalette, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QDialog, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QMenu, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
                               QSizePolicy,
                               QStackedWidget, QVBoxLayout, QWidget)

import core
import install
import net
import updater
from version import REPO, VERSION

APP_TITLE = "Modpack Setup Tool"
ACCENT = {"light": "#2e6b4f", "dark": "#7cc29b"}
THEMES = {
    "light": {"ink": "#1f1f1d", "paper": "#f5f4f1", "surface": "#ffffff", "line": "#dcd9d2", "border": "#c8c4bb",
              "hover": "#ebe9e4", "sub": "#69665e", "on_accent": "#ffffff", "danger": "#a33a2f", "side": "#ecebe6"},
    "dark": {"ink": "#ecebe6", "paper": "#1b1c1a", "surface": "#252623", "line": "#363733", "border": "#4a4b45",
             "hover": "#30312d", "sub": "#a3a097", "on_accent": "#12231a", "danger": "#e0786c", "side": "#222320"},
}
C = {}
FOLDER = QFileDialog.Option.ShowDirsOnly


def palette_for(name):
    C.clear()
    C.update(THEMES.get(name, THEMES["light"]))
    C["accent"] = ACCENT.get(name, ACCENT["light"])


def style_sheet():
    return """
QWidget {{ color: {ink}; font-family: "Yu Gothic UI", "Meiryo UI", "Noto Sans CJK JP", sans-serif; font-size: 13px; }}
QWidget#root, QStackedWidget, QWidget#page {{ background: {paper}; }}
QWidget#side {{ background: {side}; }}
QLabel {{ background: transparent; }}
QLabel#h1 {{ font-size: 22px; font-weight: bold; }}
QLabel#h2 {{ font-size: 14px; font-weight: bold; }}
QLabel#sub {{ color: {sub}; }}
QLabel#brand {{ font-size: 13px; font-weight: bold; }}
QLabel#bad {{ color: {danger}; }}
QFrame#rule {{ background: {line}; max-height: 1px; min-height: 1px; border: 0; }}
QFrame#card {{ background: {surface}; border: 1px solid {line}; border-radius: 6px; }}
QFrame#card:hover {{ border-color: {border}; }}
QLabel#tile {{ background: {hover}; color: {sub}; border-radius: 6px; font-size: 20px; font-weight: bold; }}
QLabel#status {{ color: {ink}; background: {surface}; border: 1px solid {line}; border-left: 3px solid {accent};
                 padding: 10px 14px; }}
QPlainTextEdit#log {{ background: {surface}; border: 1px solid {line}; border-radius: 5px; padding: 6px;
                      font-family: "Cascadia Mono", Consolas, "MS Gothic", monospace; font-size: 12px;
                      selection-background-color: {accent}; selection-color: {on_accent}; }}
QMenu {{ background: {surface}; border: 1px solid {border}; padding: 4px; }}
QMenu::item {{ padding: 7px 18px; }}
QMenu::item:selected {{ background: {hover}; color: {ink}; }}
QPushButton#more {{ padding: 7px 12px; }}
QPushButton#more::menu-indicator {{ width: 0; }}
QFrame#drop {{ border: 1px dashed {border}; border-radius: 6px; background: {surface}; }}
QFrame#drop[over="true"] {{ border: 1px solid {accent}; background: {hover}; }}
QPushButton {{ background: {surface}; border: 1px solid {border}; border-radius: 5px; padding: 7px 14px; }}
QPushButton:hover {{ background: {hover}; }}
QPushButton:disabled {{ color: {sub}; background: transparent; border-color: {line}; }}
QPushButton#primary {{ background: {accent}; border-color: {accent}; color: {on_accent}; font-weight: bold; padding: 9px 22px; }}
QPushButton#primary:hover {{ background: {accent}; border-color: {ink}; }}
QPushButton#primary:disabled {{ background: {line}; border-color: {line}; color: {sub}; }}
QPushButton#danger {{ color: {danger}; }}
QPushButton#nav {{ background: transparent; border: 0; border-left: 3px solid transparent; border-radius: 0;
                   text-align: left; padding: 10px 16px; color: {sub}; font-size: 14px; }}
QPushButton#nav:hover {{ background: {hover}; }}
QPushButton#nav:checked {{ color: {ink}; border-left-color: {accent}; font-weight: bold; background: {paper}; }}
QPushButton#seg {{ border-radius: 0; padding: 7px 18px; }}
QPushButton#seg:checked {{ background: {ink}; color: {paper}; border-color: {ink}; }}
QProgressBar {{ background: {line}; border: 0; border-radius: 3px; max-height: 6px; min-height: 6px; }}
QProgressBar::chunk {{ background: {accent}; border-radius: 3px; }}
QScrollArea {{ background: transparent; border: 0; }}
QScrollBar:vertical {{ background: transparent; width: 9px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {border}; border-radius: 3px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QDialog, QMessageBox {{ background: {paper}; }}
""".format(**C)


def apply_theme(name):
    palette_for(name)
    app = QApplication.instance()
    palette = QPalette()
    roles = QPalette.ColorRole
    for role, key in ((roles.Window, "paper"), (roles.WindowText, "ink"), (roles.Base, "surface"), (roles.Text, "ink"),
                      (roles.Button, "surface"), (roles.ButtonText, "ink"), (roles.ToolTipBase, "surface"),
                      (roles.ToolTipText, "ink")):
        palette.setColor(role, QColor(C[key]))
    app.setPalette(palette)
    app.setStyleSheet(style_sheet())


# ------------------------------------------------------------------ 小さな部品

def label(text="", name=None, wrap=False):
    w = QLabel(text)
    if name:
        w.setObjectName(name)
    w.setWordWrap(wrap)
    return w


def button(text, name=None, slot=None):
    b = QPushButton(text)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if name:
        b.setObjectName(name)
    if slot:
        b.clicked.connect(slot)
    return b


def rule():
    f = QFrame()
    f.setObjectName("rule")
    f.setFrameShape(QFrame.Shape.NoFrame)
    return f


def ask(parent, title, text, yes="はい", no="いいえ"):
    box = QMessageBox(QMessageBox.Icon.Question, title, text, parent=parent)
    ok = box.addButton(yes, QMessageBox.ButtonRole.YesRole)
    box.addButton(no, QMessageBox.ButtonRole.NoRole)
    box.exec()
    return box.clickedButton() is ok


def notice(parent, title, text, icon=QMessageBox.Icon.Information):
    box = QMessageBox(icon, title, text, parent=parent)
    box.addButton("閉じる", QMessageBox.ButtonRole.AcceptRole)
    box.exec()


class Elided(QLabel):
    """長いパスを、真ん中を省いて1行に収める"""

    def __init__(self, text="", dim=False):
        super().__init__()
        self.full = ""
        self.dim = dim
        self.setMinimumWidth(60)
        self.set(text)

    def set(self, text):
        self.full = text
        self.setToolTip(text)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setPen(QColor(C["sub"] if self.dim else C["ink"]))
        p.setFont(self.font())
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                   QFontMetrics(self.font()).elidedText(self.full, Qt.TextElideMode.ElideMiddle, self.width()))

    def sizeHint(self):
        return QSize(200, QFontMetrics(self.font()).height() + 6)


class Segmented(QWidget):
    """並べたボタンから1つ選ぶ（数値などの選択用）"""
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.lay = QHBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(0)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.items = []

    def set_items(self, items, current=None):
        for b in self.group.buttons():
            self.group.removeButton(b)
            b.deleteLater()
        self.items = []
        while self.lay.count():
            self.lay.takeAt(0)
        for text, value in items:
            b = QPushButton(text)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setMinimumWidth(QFontMetrics(b.font()).horizontalAdvance(text) + 40)
            b.clicked.connect(lambda _=False: self.changed.emit())
            self.group.addButton(b)
            self.lay.addWidget(b)
            self.items.append((b, value))
        self.lay.addStretch(1)
        self.set_current(current if current is not None else (items[0][1] if items else None))

    def set_current(self, value):
        for b, v in self.items:
            b.setChecked(v == value)
        if self.items and not any(b.isChecked() for b, _ in self.items):
            self.items[0][0].setChecked(True)

    def currentData(self):
        return next((v for b, v in self.items if b.isChecked()), None)


class Check(QCheckBox):
    def __init__(self, text):
        super().__init__(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self):
        m = QFontMetrics(self.font())
        return QSize(m.horizontalAdvance(self.text()) + 30, 24)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRect(0, (self.height() - 16) // 2, 16, 16)
        on = self.isChecked()
        p.setPen(QPen(QColor(C["accent"] if on else C["border"]), 1.2))
        p.setBrush(QColor(C["accent"] if on else C["surface"]))
        p.drawRoundedRect(box, 3, 3)
        if on:
            p.setPen(QPen(QColor(C["on_accent"]), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            x, y = box.x(), box.y()
            p.drawPolyline([p_(x + 3.5, y + 8.5), p_(x + 6.5, y + 11.5), p_(x + 12, y + 4.5)])
        p.setPen(QColor(C["ink"] if self.isEnabled() else C["sub"]))
        p.drawText(QRect(26, 0, self.width() - 26, self.height()), Qt.AlignmentFlag.AlignVCenter, self.text())


def p_(x, y):
    from PySide6.QtCore import QPointF
    return QPointF(x, y)


def page_layout(widget):
    widget.setObjectName("page")
    lay = QVBoxLayout(widget)
    lay.setContentsMargins(36, 30, 36, 26)
    lay.setSpacing(0)
    return lay


def row(title, value_widget, *buttons, hint=None):
    box = QWidget()
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 10, 0, 10)
    lay.setSpacing(4)
    top = QHBoxLayout()
    top.setSpacing(12)
    name = label(title, "sub")
    name.setFixedWidth(176)
    top.addWidget(name)
    top.addWidget(value_widget, 1)
    for b in buttons:
        top.addWidget(b)
    lay.addLayout(top)
    if hint:
        h = label(hint, "sub", True)
        h.setContentsMargins(188, 0, 0, 0)
        lay.addWidget(h)
    return box


# ------------------------------------------------------------------ 信号

class Bus(QObject):
    loaded = Signal(object)
    load_failed = Signal(str)
    progress = Signal(float, str)
    installed = Signal(object)
    install_failed = Signal(str)
    update_found = Signal(object, bool)
    update_none = Signal(bool)
    update_failed = Signal(bool)
    update_progress = Signal(int)
    update_ready = Signal(object)
    update_error = Signal(str)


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
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def open_launcher():
    candidates = []
    if sys.platform == "win32":
        for key in ("ProgramFiles(x86)", "ProgramFiles"):
            base = os.environ.get(key)
            if base:
                candidates.append(Path(base) / "Minecraft Launcher" / "MinecraftLauncher.exe")
        for exe in candidates:
            if exe.is_file():
                subprocess.Popen([str(exe)], close_fds=True)
                return True
        try:
            os.startfile("shell:AppsFolder\\Microsoft.4297127D64EC6_8wekyb3d8bbwe!Minecraft")
            return True
        except OSError:
            return False
    return False


# ------------------------------------------------------------------ 導入のページ

class ImportPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.pack = None
        self.cancel = threading.Event()
        self.result = None
        lay = page_layout(self)
        self.stack = QStackedWidget()
        lay.addWidget(self.stack)
        self.build_empty()
        self.build_ready()
        self.build_working()
        self.build_done()
        self.build_failed()
        win.bus.loaded.connect(self.on_loaded)
        win.bus.load_failed.connect(self.on_load_failed)
        win.bus.progress.connect(self.on_progress)
        win.bus.installed.connect(self.on_installed)
        win.bus.install_failed.connect(self.on_failed)

    def show_state(self, index):
        self.stack.setCurrentIndex(index)

    # 0: 空
    def build_empty(self):
        w = QWidget()
        w.setObjectName("page")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(label("共有フォルダを読み込む", "h1"))
        lay.addSpacing(8)
        lay.addWidget(label("受け取った共有フォルダ（または zip）を選ぶと、専用のプロファイルを作って、MOD を自動で入れます。Prism Launcher の書き出し（zip）と Modrinth の .mrpack もそのまま使えます。", "sub", True))
        lay.addSpacing(22)
        self.drop = QFrame()
        self.drop.setObjectName("drop")
        self.drop.setMinimumHeight(190)
        d = QVBoxLayout(self.drop)
        d.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.drop_text = label("ここにフォルダまたは zip をドラッグしてください", "h2")
        self.drop_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        d.addWidget(self.drop_text)
        d.addSpacing(14)
        buttons = QHBoxLayout()
        buttons.setAlignment(Qt.AlignmentFlag.AlignCenter)
        buttons.addWidget(button("フォルダを選ぶ", slot=self.pick_folder))
        buttons.addWidget(button("zip を選ぶ", slot=self.pick_zip))
        d.addLayout(buttons)
        lay.addWidget(self.drop)
        lay.addSpacing(22)
        lay.addWidget(label("導入の流れ", "h2"))
        lay.addSpacing(6)
        for text in ("1.  共有フォルダを読み込む", "2.  内容と導入先を確認して「導入する」", "3.  Minecraft Launcher でプロファイルを選んで起動"):
            lay.addWidget(label(text, "sub"))
        lay.addStretch(1)
        self.stack.addWidget(w)

    def pick_folder(self):
        path = QFileDialog.getExistingDirectory(self, "共有フォルダを選ぶ", "", FOLDER)
        if path:
            self.load(path)

    def pick_zip(self):
        path, _ = QFileDialog.getOpenFileName(self, "共有の zip を選ぶ", "", "共有ファイル (*.zip *.mrpack);;すべてのファイル (*)")
        if path:
            self.load(path)

    def load(self, path):
        self.drop_text.setText("読み込んでいます…")
        self.show_state(0)

        def work():
            try:
                self.win.bus.loaded.emit(core.load_pack(path))
            except core.PackError as error:
                self.win.bus.load_failed.emit(str(error))
            except Exception:
                write_log(traceback.format_exc())
                self.win.bus.load_failed.emit("読み込み中に予期しないエラーが起きました。")
        threading.Thread(target=work, daemon=True).start()

    def on_load_failed(self, message):
        self.drop_text.setText("ここにフォルダまたは zip をドラッグしてください")
        notice(self.win, "読み込めませんでした", message, QMessageBox.Icon.Warning)

    # 1: 確認
    def build_ready(self):
        w = QWidget()
        w.setObjectName("page")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        self.r_name = label("", "h1", True)
        self.r_info = label("", "sub", True)
        self.r_note = label("", "sub", True)
        self.r_state = label("", "sub")
        lay.addWidget(self.r_name)
        lay.addSpacing(6)
        lay.addWidget(self.r_info)
        lay.addWidget(self.r_note)
        lay.addWidget(self.r_state)
        lay.addSpacing(14)
        lay.addWidget(rule())
        self.v_launcher, self.v_game = Elided(), Elided()
        self.b_launcher = button("変更", slot=self.change_launcher)
        self.b_game = button("変更", slot=self.change_game)
        lay.addWidget(row("ランチャーのフォルダ", self.v_launcher, self.b_launcher,
                          hint="Minecraft Launcher のデータが入っている場所です（ふつうは .minecraft）。"))
        lay.addWidget(row("ゲームフォルダ", self.v_game, self.b_game,
                          hint="MOD・設定・セーブデータは、このフォルダの中に入ります。ふだんの .minecraft とは別になります。"))
        self.memory = Segmented()
        lay.addWidget(row("使うメモリ", self.memory, hint="多すぎると重くなることがあります。迷ったらそのままで大丈夫です。"))
        self.server_check = Check("")
        lay.addWidget(row("サーバー", self.server_check))
        lay.addWidget(rule())
        lay.addStretch(1)
        buttons = QHBoxLayout()
        buttons.addWidget(button("別の共有を選ぶ", slot=self.reset))
        buttons.addStretch(1)
        self.go = button("導入する", "primary", self.start)
        buttons.addWidget(self.go)
        lay.addLayout(buttons)
        self.stack.addWidget(w)

    def on_loaded(self, pack):
        if self.pack:
            self.pack.cleanup()
        self.pack = pack
        s = self.win.settings
        record = s.record(pack.id)
        self.launcher_dir = Path(s["launcher_dir"]) if core.valid_launcher_dir(s["launcher_dir"]) else core.detect_launcher_dir()
        base = Path(s["instances_dir"]) if s["instances_dir"] else None
        if record and record.get("game_dir"):
            self.game_dir = Path(record["game_dir"])
        elif self.launcher_dir:
            self.game_dir = (base or core.default_instances_dir(self.launcher_dir)) / pack.folder_name
        else:
            self.game_dir = None
        self.r_name.setText(pack.name)
        size = pack.local_bytes / 1024 / 1024
        bits = [f"Minecraft {pack.minecraft}", pack.loader_label, f"MOD {pack.mod_count}個"]
        if pack.local_mods:
            bits.append(f"{size:.0f} MB")
        self.r_info.setText("  ・  ".join(bits))
        extra = []
        if pack.pack_version:
            extra.append(f"版 {pack.pack_version}")
        if pack.author:
            extra.append(f"作成: {pack.author}")
        if pack.notes:
            extra.append(pack.notes)
        self.r_note.setText("  ・  ".join(extra))
        self.r_note.setVisible(bool(extra))
        self.r_state.setText("導入済みです。この内容に更新します。" if record else "")
        self.r_state.setVisible(bool(record))
        choices = install.memory_choices()
        default = install.default_memory(pack)
        self.memory.set_items([(f"{mb // 1024} GB", mb) for mb in choices],
                              default if default in choices else min(choices, key=lambda mb: abs(mb - default)))
        has_server = bool(pack.server_address)
        self.server_check.setText(f"参加先に {pack.server_address} を追加する" if has_server else "（この共有には参加先の指定がありません）")
        self.server_check.setChecked(has_server)
        self.server_check.setEnabled(has_server)
        self.refresh_paths()
        self.show_state(1)

    def refresh_paths(self):
        self.v_launcher.set(str(self.launcher_dir) if self.launcher_dir else "見つかりません（「変更」で選んでください）")
        self.v_game.set(str(self.game_dir) if self.game_dir else "—")
        self.go.setEnabled(bool(self.launcher_dir and self.game_dir))

    def change_launcher(self):
        path = QFileDialog.getExistingDirectory(self, "Minecraft Launcher のフォルダ（.minecraft）を選ぶ", str(self.launcher_dir or ""), FOLDER)
        if not path:
            return
        if not core.valid_launcher_dir(path):
            notice(self.win, "ここは使えません",
                   "このフォルダには launcher_profiles.json がありません。\nMinecraft Launcher のデータが入っているフォルダ（ふつうは .minecraft）を選んでください。\n\n"
                   "見つからないときは、Minecraft Launcher を一度起動してから、もう一度お試しください。", QMessageBox.Icon.Warning)
            return
        self.launcher_dir = Path(path)
        self.win.settings["launcher_dir"] = path
        self.win.settings.save()
        if not self.win.settings["instances_dir"] and not self.win.settings.record(self.pack.id):
            self.game_dir = core.default_instances_dir(self.launcher_dir) / self.pack.folder_name
        self.refresh_paths()

    def change_game(self):
        path = QFileDialog.getExistingDirectory(self, "ゲームフォルダを置く場所を選ぶ", str(self.game_dir.parent if self.game_dir else ""), FOLDER)
        if path:
            chosen = Path(path)
            self.game_dir = chosen if chosen.name == self.pack.folder_name else chosen / self.pack.folder_name
            self.refresh_paths()

    def reset(self):
        if self.pack:
            self.pack.cleanup()
            self.pack = None
        self.drop_text.setText("ここにフォルダまたは zip をドラッグしてください")
        self.show_state(0)

    def start(self):
        while core.launcher_running():
            box = QMessageBox(QMessageBox.Icon.Warning, "Minecraft Launcher が開いています",
                              "ランチャーを開いたままだと、追加したプロファイルが消えることがあります。\nランチャーを閉じてから進めてください。", parent=self.win)
            box.addButton("閉じたので続ける", QMessageBox.ButtonRole.AcceptRole)
            force = box.addButton("このまま続ける", QMessageBox.ButtonRole.DestructiveRole)
            stop = box.addButton("やめる", QMessageBox.ButtonRole.RejectRole)
            box.exec()
            if box.clickedButton() is stop:
                return
            if box.clickedButton() is force:
                break
        opt = install.Options(self.launcher_dir, self.game_dir, self.memory.currentData() or 4096, self.server_check.isChecked())
        self.cancel = threading.Event()
        self.w_title.setText(f"「{self.pack.name}」を導入しています")
        self.w_text.setText("準備しています")
        self.w_bar.setValue(0)
        self.w_cancel.setEnabled(True)
        self.show_state(2)
        self.win.busy(True)
        pack, bus, cancel = self.pack, self.win.bus, self.cancel
        write_log(f"--- {datetime.now():%Y-%m-%d %H:%M:%S} {pack.name} / {pack.minecraft} / {pack.loader_label} ---")

        def work():
            try:
                result = install.run_install(pack, opt, lambda f, t: bus.progress.emit(f, t), cancel, write_log)
                bus.installed.emit((result, opt))
            except net.Cancelled:
                bus.install_failed.emit("中止しました。途中までのファイルは残っています。もう一度「導入する」を押すと、続きから進みます。")
            except core.PackError as error:
                write_log(str(error))
                bus.install_failed.emit(str(error))
            except Exception as error:
                write_log(traceback.format_exc())
                bus.install_failed.emit(f"予期しないエラーが起きました。\n{type(error).__name__}: {error}")
        threading.Thread(target=work, daemon=True).start()

    # 2: 作業中
    def build_working(self):
        w = QWidget()
        w.setObjectName("page")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        self.w_title = label("", "h1", True)
        lay.addWidget(self.w_title)
        lay.addSpacing(20)
        self.w_text = label("", "sub", True)
        lay.addWidget(self.w_text)
        lay.addSpacing(10)
        self.w_bar = QProgressBar()
        self.w_bar.setRange(0, 1000)
        self.w_bar.setTextVisible(False)
        lay.addWidget(self.w_bar)
        lay.addSpacing(12)
        lay.addWidget(label("このウィンドウは開いたままにしてください。MOD が多いと数分かかります。", "sub", True))
        lay.addStretch(1)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.w_cancel = button("中止", slot=self.stop)
        buttons.addWidget(self.w_cancel)
        lay.addLayout(buttons)
        self.stack.addWidget(w)

    def stop(self):
        self.cancel.set()
        self.w_cancel.setEnabled(False)
        self.w_text.setText("中止しています…")

    def on_progress(self, fraction, text):
        self.w_bar.setValue(int(fraction * 1000))
        if not self.cancel.is_set():
            self.w_text.setText(text)

    # 3: 完了
    def build_done(self):
        w = QWidget()
        w.setObjectName("page")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(label("導入が完了しました", "h1"))
        lay.addSpacing(10)
        self.d_text = label("", None, True)
        lay.addWidget(self.d_text)
        lay.addSpacing(14)
        self.d_detail = label("", "sub", True)
        lay.addWidget(self.d_detail)
        lay.addSpacing(20)
        lay.addWidget(label("次にやること", "h2"))
        lay.addSpacing(6)
        self.d_next = label("", "sub", True)
        lay.addWidget(self.d_next)
        lay.addStretch(1)
        buttons = QHBoxLayout()
        buttons.addWidget(button("ゲームフォルダを開く", slot=lambda: open_path(self.result.game_dir)))
        buttons.addWidget(button("続けて別の共有を読み込む", slot=self.reset))
        buttons.addStretch(1)
        buttons.addWidget(button("ランチャーを開く", "primary", self.launch))
        lay.addLayout(buttons)
        self.stack.addWidget(w)

    def launch(self):
        record = self.win.settings.record(self.pack.id) if self.pack else None
        if record:
            self.win.play(record)
        elif not open_launcher():
            notice(self.win, "ランチャーを開けませんでした", "Minecraft Launcher を手動で開いてください。")

    def on_installed(self, payload):
        result, opt = payload
        self.result = result
        pack = self.pack
        self.win.busy(False)
        record = {"id": pack.id, "name": pack.name, "minecraft": pack.minecraft, "loader": pack.loader_label,
                  "game_dir": str(result.game_dir), "launcher_dir": str(opt.launcher_dir),
                  "profile": core.profile_key(pack.id), "installed_at": datetime.now().strftime("%Y-%m-%d %H:%M")}
        self.win.settings.put_record(record)
        self.win.installed_page.refresh()
        self.d_text.setText(f"「{pack.name}」を Minecraft Launcher に追加しました。")
        parts = [f"MOD を {result.copied + result.downloaded} 個、新しく配置しました"
                 if (result.copied + result.downloaded) else "MOD はすべて最新でした"]
        if result.removed:
            parts.append(f"共有から外れた MOD を {result.removed} 個、取り除きました")
        if result.server_added:
            parts.append(f"参加先「{pack.server_address}」を登録しました")
        if result.extra:
            parts.append(f"共有にない MOD が {result.extra} 個入っています（自分で入れたものは、そのままにしています）")
        self.d_detail.setText("\n".join(parts))
        self.d_next.setText(f"1.  Minecraft Launcher を開きます。\n2.  「プレイ」ボタンの左にあるメニューで、「{pack.name}」を選びます。\n3.  「プレイ」を押します。初回は、足りないファイルの取得で少し時間がかかります。")
        self.show_state(3)

    # 4: 失敗
    def build_failed(self):
        w = QWidget()
        w.setObjectName("page")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(label("導入できませんでした", "h1"))
        lay.addSpacing(14)
        self.f_text = label("", None, True)
        self.f_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.f_text)
        lay.addSpacing(10)
        lay.addWidget(label("原因が分からないときは、ログを開いて、内容を管理者に見せてください。", "sub", True))
        lay.addStretch(1)
        buttons = QHBoxLayout()
        buttons.addWidget(button("ログを開く", slot=lambda: open_path(log_path())))
        buttons.addStretch(1)
        buttons.addWidget(button("戻る", slot=lambda: self.show_state(1) if self.pack else self.show_state(0)))
        buttons.addWidget(button("もう一度試す", "primary", self.start))
        lay.addLayout(buttons)
        self.stack.addWidget(w)

    def on_failed(self, message):
        self.win.busy(False)
        self.f_text.setText(message)
        self.show_state(4)


# ------------------------------------------------------------------ 導入済み

def profile_pixmap(icon, size):
    """ランチャーのアイコン（data URI の PNG）を絵にする。無ければ None"""
    if isinstance(icon, str) and icon.startswith("data:image/png;base64,"):
        pix = QPixmap()
        try:
            import base64
            if pix.loadFromData(base64.b64decode(icon.split(",", 1)[1])):
                return pix.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                                  Qt.TransformationMode.SmoothTransformation)
        except ValueError:
            pass
    return None


class PackCard(QFrame):
    CARD_WIDTH = 300

    def __init__(self, page, record):
        super().__init__()
        self.setObjectName("card")
        self.setMinimumWidth(self.CARD_WIDTH - 40)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        r = record
        profile = core.get_profile(r.get("launcher_dir", ""), r.get("profile", "")) or {}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 14)
        lay.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(12)
        tile = QLabel()
        tile.setObjectName("tile")
        tile.setFixedSize(52, 52)
        tile.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pix = profile_pixmap(profile.get("icon"), 52)
        if pix:
            tile.setPixmap(pix)
            tile.setStyleSheet("background: transparent;")
        else:
            tile.setText((r.get("name") or "?")[:1])
        top.addWidget(tile, 0, Qt.AlignmentFlag.AlignTop)
        text = QVBoxLayout()
        text.setSpacing(3)
        name = Elided(r.get("name", ""))
        name.setObjectName("h2")
        text.addWidget(name)
        text.addWidget(label(f"{r.get('minecraft', '')}  ・  {r.get('loader', '')}", "sub"))
        played = r.get("last_played")
        text.addWidget(label(f"最後に遊んだ日  {played}" if played else f"導入した日  {r.get('installed_at', '')}", "sub"))
        text.addStretch(1)
        top.addLayout(text, 1)
        lay.addLayout(top)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        missing = not profile
        play = button("遊ぶ", "primary", lambda _=False: page.win.play(r))
        play.setEnabled(not missing)
        buttons.addWidget(play, 1)
        more = button("その他", "more")
        menu = QMenu(more)
        menu.addAction("ゲームフォルダを開く", lambda: open_path(r.get("game_dir", "")))
        menu.addAction("mods フォルダを開く", lambda: open_path(str(Path(r.get("game_dir", "")) / "mods")))
        menu.addSeparator()
        menu.addAction("ランチャーから外す", lambda: page.remove(r))
        more.setMenu(menu)
        buttons.addWidget(more)
        lay.addLayout(buttons)
        if missing:
            note = label("ランチャーに見つかりません。もう一度導入してください。", "bad", wrap=True)
            lay.insertWidget(1, note)


class InstalledPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.cards = []
        self.columns = 0
        lay = page_layout(self)
        lay.addWidget(label("導入済み", "h1"))
        lay.addSpacing(8)
        lay.addWidget(label("このツールで導入した起動構成です。「遊ぶ」で Minecraft Launcher を開きます。", "sub"))
        lay.addSpacing(16)
        self.status = label("", "status", wrap=True)
        self.status.hide()
        lay.addWidget(self.status)
        lay.addSpacing(4)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.holder = QWidget()
        self.holder.setObjectName("page")
        outer = QVBoxLayout(self.holder)
        outer.setContentsMargins(0, 8, 4, 0)
        self.grid = QGridLayout()
        self.grid.setSpacing(14)
        outer.addLayout(self.grid)
        self.empty = label("まだ導入したものはありません。「導入」から共有を読み込むと、ここに並びます。", "sub", wrap=True)
        outer.addWidget(self.empty)
        outer.addStretch(1)
        self.scroll.setWidget(self.holder)
        self.scroll.viewport().installEventFilter(self)
        lay.addWidget(self.scroll, 1)
        self.refresh()

    def show_status(self, text):
        self.status.setText(text)
        self.status.setVisible(bool(text))

    def refresh(self):
        for card in self.cards:
            self.grid.removeWidget(card)
            card.hide()
            card.setParent(None)
            card.deleteLater()
        records = sorted(self.win.settings["installed"],
                         key=lambda r: (max(r.get("last_played") or "", r.get("installed_at") or ""), bool(r.get("last_played"))),
                         reverse=True)
        self.cards = [PackCard(self, r) for r in records]
        self.empty.setVisible(not self.cards)
        self.columns = 0
        self.arrange()

    def arrange(self):
        width = max(1, self.scroll.viewport().width() - 4)
        columns = max(1, min(3, (width + 14) // (PackCard.CARD_WIDTH + 14)))
        if columns == self.columns and all(self.grid.indexOf(c) >= 0 for c in self.cards):
            return
        self.columns = columns
        for card in self.cards:
            self.grid.removeWidget(card)
        for i, card in enumerate(self.cards):
            self.grid.addWidget(card, i // columns, i % columns)
        for c in range(3):
            self.grid.setColumnStretch(c, 1 if c < columns else 0)

    def eventFilter(self, obj, event):
        if obj is self.scroll.viewport() and event.type() == QEvent.Type.Resize:
            QTimer.singleShot(0, self.arrange)
        return False

    def remove(self, record):
        if not ask(self, "ランチャーから外す",
                   f"「{record['name']}」を Minecraft Launcher の一覧から外します。\nゲームフォルダの中身（MOD・セーブデータ）は消さずに残します。",
                   "外す", "やめる"):
            return
        if core.launcher_running():
            notice(self.win, "ランチャーを閉じてください", "Minecraft Launcher が開いています。閉じてから、もう一度お試しください。", QMessageBox.Icon.Warning)
            return
        try:
            core.remove_profile(record["launcher_dir"], record["profile"])
        except core.PackError as error:
            notice(self.win, "外せませんでした", str(error), QMessageBox.Icon.Warning)
            return
        self.win.settings.drop_record(record["id"])
        self.show_status("")
        self.refresh()


class LogsPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.text = ""
        self.path = None
        self.record_id = None
        lay = page_layout(self)
        lay.addWidget(label("ログ", "h1"))
        lay.addSpacing(8)
        lay.addWidget(label("うまく起動しないときは、ここからログをコピーして、共有をくれた人に送ってください。", "sub", wrap=True))
        lay.addSpacing(18)

        pick = QHBoxLayout()
        pick.setSpacing(10)
        self.profile_label = label("起動構成", "sub")
        pick.addWidget(self.profile_label)
        self.profile = button("", "more")
        self.profile_menu = QMenu(self.profile)
        self.profile.setMenu(self.profile_menu)
        pick.addWidget(self.profile)
        pick.addStretch(1)
        lay.addLayout(pick)
        lay.addSpacing(12)
        self.kind = Segmented()
        self.kind.changed.connect(self.load)
        lay.addWidget(self.kind)
        lay.addSpacing(10)
        self.hint = label("", "sub", wrap=True)
        lay.addWidget(self.hint)
        lay.addSpacing(8)

        self.view = QPlainTextEdit()
        self.view.setObjectName("log")
        self.view.setReadOnly(True)
        self.view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.view.setTabStopDistance(QFontMetrics(self.view.font()).horizontalAdvance(" ") * 4)
        lay.addWidget(self.view, 1)
        lay.addSpacing(12)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.only = Check("エラーと警告だけ")
        self.only.toggled.connect(lambda _=False: self.show_text())
        bottom.addWidget(self.only)
        bottom.addStretch(1)
        self.status = label("", "sub")
        bottom.addWidget(self.status)
        bottom.addWidget(button("最新にする", None, self.load))
        self.folder_btn = button("場所を開く", None, self.open_folder)
        bottom.addWidget(self.folder_btn)
        self.copy_btn = button("コピー", "primary", self.copy)
        bottom.addWidget(self.copy_btn)
        lay.addLayout(bottom)

        self.kind.set_items([(name, key) for key, name, _, _ in core.log_sources("", "")], "game")
        self.refresh()

    def records(self):
        return sorted(self.win.settings["installed"],
                      key=lambda r: max(r.get("last_played") or "", r.get("installed_at") or ""), reverse=True)

    def refresh(self):
        records = self.records()
        if self.record_id not in [r["id"] for r in records]:
            self.record_id = records[0]["id"] if records else None
        self.profile_menu.clear()
        for r in records:
            self.profile_menu.addAction(r["name"], lambda rid=r["id"]: self.pick(rid))
        self.profile.setVisible(bool(records))
        self.profile_label.setVisible(bool(records))
        self.load()

    def pick(self, record_id):
        self.record_id = record_id
        self.load()

    def current_record(self):
        return self.win.settings.record(self.record_id) if self.record_id else None

    def launcher_dir(self):
        record = self.current_record()
        if record and core.valid_launcher_dir(record.get("launcher_dir", "")):
            return record["launcher_dir"]
        saved = self.win.settings["launcher_dir"]
        return saved if core.valid_launcher_dir(saved) else core.detect_launcher_dir()

    def load(self):
        record = self.current_record()
        self.profile.setText(f"{record['name']}  ▾" if record else "")
        key = self.kind.currentData()
        sources = {k: (path, hint) for k, _, path, hint in core.log_sources(self.launcher_dir(), record and record.get("game_dir"))}
        path, hint = sources.get(key, (None, ""))
        needs_profile = key in ("game", "crash")
        self.path = path
        self.hint.setText(hint + (f"（{record['name']}）" if needs_profile and record else ""))
        text = core.read_tail(path) if path else None
        if needs_profile and not record:
            self.text, empty = "", "導入した起動構成がまだありません。"
        elif text is None:
            self.text = ""
            empty = {"crash": "クラッシュの記録はありません。", "game": "まだ一度も起動していないようです。"}.get(key, "ログが見つかりません。")
        else:
            self.text, empty = text, ""
        self.empty_text = empty
        self.show_text()

    def show_text(self):
        launcher = self.kind.currentData() == "launcher"
        wrap = QPlainTextEdit.LineWrapMode
        self.view.setLineWrapMode(wrap.WidgetWidth if self.only.isChecked() else wrap.NoWrap)
        text = core.problems_only(self.text, launcher) if self.only.isChecked() and self.text else self.text
        if not self.text:
            self.view.setPlainText(self.empty_text)
        elif not text:
            self.view.setPlainText("エラーや警告は見つかりませんでした。")
        else:
            self.view.setPlainText(text)
            self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())
        self.copy_btn.setEnabled(bool(self.text and text))
        self.folder_btn.setEnabled(bool(self.path and Path(self.path).parent.is_dir()))
        lines = text.count("\n") + 1 if self.text and text else 0
        self.status.setText(f"{lines} 行" if lines else "")

    def copy(self):
        text = self.view.toPlainText()
        record = self.current_record()
        head = [f"Modpack Setup Tool v{VERSION}"]
        if record:
            head.append(f"{record['name']} / Minecraft {record.get('minecraft', '')} / {record.get('loader', '')}")
        if self.path:
            head.append(str(self.path))
        QApplication.clipboard().setText("\n".join(head) + "\n\n" + text)
        self.status.setText("コピーしました")
        QTimer.singleShot(2500, self.show_text)

    def open_folder(self):
        if self.path:
            open_path(str(Path(self.path).parent))


# ------------------------------------------------------------------ 設定

class SettingsPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        s = win.settings
        lay = page_layout(self)
        lay.addWidget(label("設定", "h1"))
        lay.addSpacing(22)

        lay.addWidget(label("インストール先", "h2"))
        self.v_launcher, self.v_instances = Elided(), Elided()
        lay.addWidget(row("ランチャーのフォルダ", self.v_launcher, button("変更", slot=self.pick_launcher),
                          button("自動で探す", slot=self.auto_launcher)))
        lay.addWidget(row("ゲームフォルダの場所", self.v_instances, button("変更", slot=self.pick_instances),
                          button("初期値に戻す", slot=self.reset_instances),
                          hint="導入するたびに、この中に共有ごとのフォルダを作ります。"))
        lay.addWidget(rule())
        lay.addSpacing(14)

        lay.addWidget(label("表示", "h2"))
        seg = QHBoxLayout()
        seg.setSpacing(0)
        self.themes = QButtonGroup(self)
        for key, text in (("light", "ライト"), ("dark", "ダーク")):
            b = button(text, "seg")
            b.setCheckable(True)
            b.setChecked(s["theme"] == key)
            b.clicked.connect(lambda _=False, k=key: win.set_theme(k))
            self.themes.addButton(b)
            seg.addWidget(b)
        seg.addStretch(1)
        holder = QWidget()
        holder.setLayout(seg)
        lay.addWidget(row("テーマ", holder))
        lay.addWidget(rule())
        lay.addSpacing(14)

        lay.addWidget(label("アップデート", "h2"))
        self.auto = Check("起動したときに、新しい版がないか確認する")
        self.auto.setChecked(bool(s["check_update"]))
        self.auto.toggled.connect(self.toggle_auto)
        lay.addSpacing(6)
        lay.addWidget(self.auto)
        lay.addSpacing(10)
        line = QHBoxLayout()
        self.version = label(f"今のバージョン {VERSION}", None)
        self.check_button = button("更新を確認", slot=lambda: win.check_update(True))
        line.addWidget(self.version)
        line.addSpacing(16)
        line.addWidget(self.check_button)
        line.addStretch(1)
        lay.addLayout(line)
        self.status = label("", "sub", True)
        lay.addSpacing(6)
        lay.addWidget(self.status)
        lay.addStretch(1)
        self.refresh()

    def refresh(self):
        s = self.win.settings
        found = Path(s["launcher_dir"]) if core.valid_launcher_dir(s["launcher_dir"]) else core.detect_launcher_dir()
        self.v_launcher.set(str(found) if found else "見つかりません（「変更」で選んでください）")
        if s["instances_dir"]:
            self.v_instances.set(s["instances_dir"])
        else:
            self.v_instances.set(str(core.default_instances_dir(found)) if found else "ランチャーのフォルダの中の modpacks")

    def pick_launcher(self):
        path = QFileDialog.getExistingDirectory(self, "Minecraft Launcher のフォルダ（.minecraft）を選ぶ", "", FOLDER)
        if not path:
            return
        if not core.valid_launcher_dir(path):
            notice(self.win, "ここは使えません", "このフォルダには launcher_profiles.json がありません。\nMinecraft Launcher のデータが入っているフォルダ（ふつうは .minecraft）を選んでください。", QMessageBox.Icon.Warning)
            return
        self.win.settings["launcher_dir"] = path
        self.win.settings.save()
        self.refresh()

    def auto_launcher(self):
        found = core.detect_launcher_dir()
        if not found:
            notice(self.win, "見つかりませんでした", "Minecraft Launcher のフォルダを見つけられませんでした。\nランチャーを一度起動してから、もう一度お試しください。", QMessageBox.Icon.Warning)
            return
        self.win.settings["launcher_dir"] = ""
        self.win.settings.save()
        self.refresh()

    def pick_instances(self):
        path = QFileDialog.getExistingDirectory(self, "ゲームフォルダを置く場所を選ぶ", "", FOLDER)
        if path:
            self.win.settings["instances_dir"] = path
            self.win.settings.save()
            self.refresh()

    def reset_instances(self):
        self.win.settings["instances_dir"] = ""
        self.win.settings.save()
        self.refresh()

    def toggle_auto(self, on):
        self.win.settings["check_update"] = on
        self.win.settings.save()

    def set_status(self, text, bad=False):
        self.status.setObjectName("bad" if bad else "sub")
        self.status.setStyleSheet("")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.setText(text)


# ------------------------------------------------------------------ 更新中の画面

class UpdateDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("更新しています")
        self.setModal(True)
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 22, 26, 22)
        self.text = label("更新ファイルをダウンロードしています", "h2")
        lay.addWidget(self.text)
        lay.addSpacing(12)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        lay.addWidget(self.bar)
        lay.addSpacing(10)
        lay.addWidget(label("終わると、自動で閉じて入れ替わり、また開きます。そのままお待ちください。", "sub", True))

    def keyPressEvent(self, event):
        if event.key() != Qt.Key.Key_Escape:
            super().keyPressEvent(event)

    def progress(self, percent):
        if percent < 0:
            self.bar.setRange(0, 0)
        else:
            self.bar.setRange(0, 100)
            self.bar.setValue(percent)

    def installing(self):
        self.text.setText("更新を入れています")
        self.bar.setRange(0, 0)


# ------------------------------------------------------------------ 本体

class Main(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("root")
        self.settings = core.Settings()
        self.bus = Bus()
        self.updating = False
        self.update_dialog = None
        self.working = False
        self.setWindowTitle(APP_TITLE)
        self.setAcceptDrops(True)
        self.resize(900, 640)
        self.setMinimumSize(780, 560)
        icon = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "icon.ico"
        if icon.is_file():
            self.setWindowIcon(QIcon(str(icon)))

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        side = QWidget()
        side.setObjectName("side")
        side.setFixedWidth(200)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 24, 0, 18)
        sl.setSpacing(0)
        brand = label(APP_TITLE, "brand")
        brand.setContentsMargins(19, 0, 0, 20)
        sl.addWidget(brand)
        self.pages = QStackedWidget()
        self.import_page = ImportPage(self)
        self.installed_page = InstalledPage(self)
        self.logs_page = LogsPage(self)
        self.settings_page = SettingsPage(self)
        self.nav = QButtonGroup(self)
        self.nav_buttons = []
        for i, (text, page) in enumerate((("導入", self.import_page), ("導入済み", self.installed_page),
                                          ("ログ", self.logs_page), ("設定", self.settings_page))):
            b = button(text, "nav")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, n=i: self.go(n))
            self.nav.addButton(b)
            self.nav_buttons.append(b)
            sl.addWidget(b)
            self.pages.addWidget(page)
        self.nav_buttons[0].setChecked(True)
        sl.addStretch(1)
        self.version_label = label(f"v{VERSION}", "sub")
        self.version_label.setContentsMargins(19, 0, 0, 0)
        sl.addWidget(self.version_label)
        root.addWidget(side)
        root.addWidget(self.pages, 1)

        b = self.bus
        b.update_found.connect(self.on_update_found)
        b.update_none.connect(self.on_update_none)
        b.update_failed.connect(self.on_update_failed)
        b.update_progress.connect(self.on_update_progress)
        b.update_ready.connect(self.on_update_ready)
        b.update_error.connect(self.on_update_error)
        if self.settings["check_update"] and REPO:
            QTimer.singleShot(1200, lambda: self.check_update(False))

    def go(self, index):
        self.pages.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)
        if self.pages.widget(index) is self.logs_page:
            self.logs_page.refresh()

    def play(self, record):
        """起動構成を一覧の一番上にしてから、Minecraft Launcher を開く"""
        page = self.installed_page
        name = record.get("name", "")
        running = core.launcher_running()
        if not running:
            try:
                core.touch_profile(record["launcher_dir"], record["profile"])
            except core.PackError as error:
                notice(self, "起動できませんでした", str(error), QMessageBox.Icon.Warning)
                return
        record = {**record, "last_played": datetime.now().strftime("%Y-%m-%d %H:%M")}
        self.settings.put_record(record)
        if not open_launcher():
            notice(self, "ランチャーを開けませんでした", "Minecraft Launcher を手動で開いて、「" + name + "」を選んでください。")
            return
        if running:
            text = (f"Minecraft Launcher はすでに開いています。「プレイ」ボタンの左のメニューで「{name}」を選んでから、"
                    "「プレイ」を押してください。")
        else:
            text = (f"Minecraft Launcher を開きました。「プレイ」ボタンの左のメニューが「{name}」になっているのを確かめて、"
                    "「プレイ」を押してください。")
        page.refresh()
        page.show_status(text)
        self.go(1)

    def busy(self, on):
        self.working = on
        for b in self.nav_buttons:
            b.setEnabled(not on)

    def closeEvent(self, event):
        if self.working and not ask(self, "導入の途中です", "いま閉じると、導入が途中で止まります。閉じますか？", "閉じる", "続ける"):
            event.ignore()
            return
        self.import_page.cancel.set()
        if self.import_page.pack:
            self.import_page.pack.cleanup()
        event.accept()

    def set_theme(self, name):
        self.settings["theme"] = name
        self.settings.save()
        apply_theme(name)
        self.installed_page.refresh()
        self.update()

    # ドラッグ＆ドロップ
    def dragEnterEvent(self, event):
        if not self.working and event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.import_page.drop.setProperty("over", True)
            self.import_page.drop.style().polish(self.import_page.drop)

    def dragLeaveEvent(self, event):
        self.import_page.drop.setProperty("over", False)
        self.import_page.drop.style().polish(self.import_page.drop)

    def dropEvent(self, event):
        self.dragLeaveEvent(event)
        urls = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if urls and not self.working:
            self.go(0)
            self.import_page.load(urls[0])

    # 更新
    def check_update(self, manual):
        if self.updating:
            return
        self.updating = True
        self.settings_page.check_button.setEnabled(False)
        if manual:
            self.settings_page.set_status("確認しています…")

        def work():
            try:
                found = updater.check()
                if found:
                    self.bus.update_found.emit(found, manual)
                else:
                    self.bus.update_none.emit(manual)
            except Exception:
                self.bus.update_failed.emit(manual)
        threading.Thread(target=work, daemon=True).start()

    def finish_check(self, text="", bad=False):
        self.updating = False
        self.settings_page.check_button.setEnabled(True)
        self.settings_page.set_status(text, bad)

    def on_update_none(self, manual):
        self.finish_check(f"最新の版です（{VERSION}）。" if manual else "")

    def on_update_failed(self, manual):
        self.finish_check("確認できませんでした。ネットの接続を見てから、もう一度押してください。" if manual else "", True)

    def on_update_found(self, found, manual):
        version = found[0].lstrip("v")
        if not getattr(sys, "frozen", False):
            self.finish_check(f"新しい版 {version} があります（開発中の実行では更新しません）。")
            return
        if self.working:
            self.finish_check(f"新しい版 {version} があります。導入が終わってから更新してください。")
            return
        if ask(self, "更新", f"新しい版 {version} があります。今すぐ更新しますか？\n（今のバージョン {VERSION}）", "更新する", "あとで"):
            self.update_dialog = UpdateDialog(self)
            self.update_dialog.show()

            def work():
                try:
                    self.bus.update_ready.emit(updater.download(found[1], found[2], lambda p: self.bus.update_progress.emit(p)))
                except Exception as error:
                    self.bus.update_error.emit(str(error))
            threading.Thread(target=work, daemon=True).start()
        else:
            self.finish_check(f"新しい版 {version} があります（今のバージョン {VERSION}）。")

    def on_update_progress(self, percent):
        if self.update_dialog:
            self.update_dialog.progress(percent)

    def on_update_ready(self, path):
        if self.update_dialog:
            self.update_dialog.installing()

        def run():
            try:
                subprocess.Popen([str(path), "/SILENT"])
            except OSError as error:
                self.on_update_error(str(error))
                return
            self.close()
        QTimer.singleShot(1200, run)

    def on_update_error(self, message):
        if self.update_dialog:
            self.update_dialog.close()
            self.update_dialog = None
        self.finish_check("更新できませんでした。", True)
        notice(self, "更新できませんでした", message, QMessageBox.Icon.Warning)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    settings = core.Settings()
    apply_theme(settings["theme"])
    win = Main()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
