"""共有フォルダの中身を、ランチャーのプロファイルとして仕上げる一連の流れ"""
import base64
import os
import shutil
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import core
import loaders
import net
import nbt
from core import MANIFEST, PackError
from i18n import t

EXTRA_DIRS = ("config", "resourcepacks", "shaderpacks")


@dataclass
class Options:
    launcher_dir: Path
    game_dir: Path
    memory_mb: int
    add_server: bool = True
    game_language: str = "ja_jp"  # 空なら、ゲームの言語には触らない
    keep_old: bool = False
    parallel: int = 1


@dataclass
class Result:
    version_id: str
    game_dir: Path
    copied: int = 0
    downloaded: int = 0
    removed: int = 0
    extra: int = 0
    server_added: bool = False


def total_ram_mb():
    try:
        if sys.platform == "win32":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                            ("avail", ctypes.c_ulonglong), ("tpf", ctypes.c_ulonglong), ("apf", ctypes.c_ulonglong),
                            ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("ave", ctypes.c_ulonglong)]
            s = Status()
            s.length = ctypes.sizeof(Status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
            return int(s.total // (1024 * 1024))
        return int(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") // (1024 * 1024))
    except (OSError, ValueError, AttributeError):
        return 8192


def default_memory(pack, preferred=0):
    """おすすめのメモリ。設定で決めた値があればそれを、なければ共有の指定か 4GB を使う"""
    limit = max(2048, int(total_ram_mb() * 0.6) // 512 * 512)
    return min(preferred or (pack.memory_mb if pack else 0) or 4096, limit)


def memory_choices():
    top = max(2048, int(total_ram_mb() * 0.75))
    return [gb * 1024 for gb in (2, 3, 4, 6, 8, 12, 16) if gb * 1024 <= top] or [2048]


def scaled(progress, start, end):
    return lambda fraction, text: progress(start + (end - start) * max(0.0, min(1.0, fraction)), text)


def read_manifest(game_dir):
    data = core.read_json(Path(game_dir) / MANIFEST, {})
    files = data.get("files") if isinstance(data, dict) else None
    return files if isinstance(files, dict) else {}


OLD_DIR = "mods-old"


class Shelf:
    """入れ替えや取り除きで外れる MOD を、消さずに mods-old/<日時>/ へ移しておく（新しい3回分だけ残す）"""

    def __init__(self, game_dir, enabled):
        self.root = Path(game_dir) / OLD_DIR
        self.enabled = enabled
        self.folder = None

    def put(self, path):
        if not path.is_file():
            return
        if not self.enabled:
            path.unlink()
            return
        if self.folder is None:
            self.folder = self.root / datetime.now().strftime("%Y-%m-%d_%H%M%S")
            self.folder.mkdir(parents=True, exist_ok=True)
        os.replace(path, self.folder / path.name)

    def tidy(self, keep=3):
        if self.folder is None:
            return
        for old in sorted((p for p in self.root.iterdir() if p.is_dir()), reverse=True)[keep:]:
            shutil.rmtree(old, ignore_errors=True)


def sync_mods(pack, game_dir, progress, cancel, on_mod=None, keep_old=False, parallel=1):
    """MOD を共有と同じ状態にそろえる。1つ終わるたびに on_mod(ファイル名) を呼ぶ"""
    on_mod = on_mod or (lambda name: None)
    mods_dir = Path(game_dir) / "mods"
    mods_dir.mkdir(parents=True, exist_ok=True)
    old = read_manifest(game_dir)
    wanted = {p.name: p for p in pack.local_mods}
    remote = {m.file: m for m in pack.remote_mods}
    total = len(wanted) + len(remote)
    count = max(1, total)
    stats = {"copied": 0, "downloaded": 0, "removed": 0}
    new_manifest = {}
    shelf = Shelf(game_dir, keep_old)

    for name in old:  # 前回このアプリが入れて、今回は無くなったMOD
        if name not in wanted and name not in remote and core.safe_name(name):
            target = mods_dir / name
            if target.is_file():
                shelf.put(target)
                stats["removed"] += 1

    done = 0
    for name, src in wanted.items():
        if cancel.is_set():
            raise net.Cancelled()
        progress(done / count, t("p_copy", i=done + 1, total=total, name=name))
        target = mods_dir / name
        digest = core.sha1_of(src)
        if not target.is_file() or target.stat().st_size != src.stat().st_size or core.sha1_of(target) != digest:
            if keep_old and name in old:
                shelf.put(target)
            shutil.copy2(src, target)
            stats["copied"] += 1
        new_manifest[name] = digest
        done += 1
        on_mod(name)

    if remote:
        done = _download_all(remote, mods_dir, new_manifest, stats, done, total, progress, cancel, on_mod, parallel)
    shelf.tidy()
    core.write_json(Path(game_dir) / MANIFEST, {"pack": pack.id, "files": new_manifest})
    managed = {n.lower() for n in new_manifest}
    stats["extra"] = sum(1 for p in mods_dir.iterdir() if p.is_file() and p.suffix.lower() == ".jar" and p.name.lower() not in managed)
    progress(1.0, t("p_mods_done"))
    return stats


class _Stop:
    """利用者の中止と、ほかのダウンロードの失敗の、どちらでも止まるようにする"""

    def __init__(self, cancel):
        self.cancel = cancel
        self.failed = threading.Event()

    def is_set(self):
        return self.cancel.is_set() or self.failed.is_set()


def _download_all(remote, mods_dir, manifest, stats, done, total, progress, cancel, on_mod, parallel):
    stop = _Stop(cancel)
    lock = threading.Lock()
    parts = {}
    state = {"done": done}

    def report(name):
        progress((state["done"] + sum(parts.values())) / max(1, total),
                 t("p_download", i=min(total, state["done"] + 1), total=total, name=name))

    def one(name, mod):
        if stop.is_set():
            raise net.Cancelled()
        target = mods_dir / name
        fresh = False
        if not (target.is_file() and mod.sha1 and core.sha1_of(target) == mod.sha1):
            def part(fraction):
                with lock:
                    parts[name] = fraction
                    report(name)
            try:
                net.download(mod.url, target, sha1=mod.sha1, sha512=mod.sha512, progress=part, cancel=stop, timeout=90)
            except net.Cancelled:
                raise
            except ValueError as error:
                raise PackError(str(error))
            except Exception as error:
                raise PackError(t("e_fetch_mod", name=name) + "\n" + net.explain(error))
            fresh = True
        digest = core.sha1_of(target)
        with lock:
            parts.pop(name, None)
            manifest[name] = digest
            stats["downloaded"] += fresh
            state["done"] += 1
            report(name)
        on_mod(name)

    first_error = None
    with ThreadPoolExecutor(max_workers=max(1, int(parallel))) as pool:
        jobs = [pool.submit(one, name, mod) for name, mod in remote.items()]
        for job in as_completed(jobs):
            error = job.exception()
            if error and (first_error is None or isinstance(first_error, net.Cancelled)):
                first_error = error  # 失敗に巻き込まれた中止より、もとの失敗を伝える
                stop.failed.set()
    if cancel.is_set():
        raise net.Cancelled()
    if first_error:
        raise first_error
    return state["done"]


def copy_missing(src, dst):
    for path in Path(src).rglob("*"):
        if path.is_file():
            rel = path.relative_to(src)
            target = Path(dst) / rel
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)


def check_space(pack, game_dir):
    probe = Path(game_dir)
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    need = int(pack.local_bytes * 1.2) + 600 * 1024 * 1024
    if shutil.disk_usage(probe).free < need:
        raise PackError(t("e_no_space"))


def set_language(options, code):
    """初めて導入するときだけ、ゲームの言語を決める（2回目以降は利用者の設定を残す）"""
    try:
        lines = options.read_text(encoding="utf-8", errors="replace").splitlines() if options.exists() else []
    except OSError:
        lines = []
    lines = [line for line in lines if not line.startswith("lang:")]
    options.write_text("\n".join([f"lang:{code}"] + lines) + "\n", encoding="utf-8")


def icon_value(pack):
    if pack.icon and pack.icon.stat().st_size < 300 * 1024:
        return "data:image/png;base64," + base64.b64encode(pack.icon.read_bytes()).decode("ascii")
    return "Crafting_Table"


def run_install(pack, opt, progress, cancel, log=lambda text: None, on_mod=None):
    launcher = Path(opt.launcher_dir)
    game_dir = Path(opt.game_dir)
    if not core.valid_launcher_dir(launcher):
        raise PackError(t("e_bad_launcher"))
    try:
        progress(0.0, t("p_prepare"))
        check_space(pack, game_dir)
        game_dir.mkdir(parents=True, exist_ok=True)
        core.backup_profiles(launcher)

        version_id = loaders.install_loader(pack, launcher, scaled(progress, 0.02, 0.45), cancel, log)
        if cancel.is_set():
            raise net.Cancelled()
        stats = sync_mods(pack, game_dir, scaled(progress, 0.45, 0.90), cancel, on_mod, opt.keep_old, opt.parallel)

        progress(0.91, t("p_config"))
        options = game_dir / "options.txt"
        first_time = not options.exists()
        for base in pack.copy_roots:
            for name in EXTRA_DIRS:
                if (base / name).is_dir():
                    copy_missing(base / name, game_dir / name)
            for name in ("options.txt", "servers.dat"):
                if (base / name).is_file() and not (game_dir / name).exists():
                    shutil.copy2(base / name, game_dir / name)
        if first_time and opt.game_language:
            set_language(options, opt.game_language)

        server_added = False
        if opt.add_server and pack.server_address:
            progress(0.94, t("p_server"))
            try:
                server_added = nbt.add_server(game_dir / "servers.dat", pack.server_name, pack.server_address)
            except (ValueError, OSError):
                server_added = False  # 登録できなくても、導入そのものは続ける

        progress(0.97, t("p_profile"))
        core.set_profile(launcher, core.profile_key(pack.id), {
            "name": pack.name, "type": "custom", "lastVersionId": version_id, "gameDir": str(game_dir),
            "javaArgs": core.java_args(opt.memory_mb), "icon": icon_value(pack), "lastUsed": core.now_iso()})
        progress(1.0, t("p_done"))
    except OSError as error:
        raise PackError(t("e_write") + f"\n{error}")
    return Result(version_id, game_dir, stats["copied"], stats["downloaded"], stats["removed"], stats["extra"], server_added)
