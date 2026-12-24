"""設定、共有フォルダ（パック）の読み込み、ランチャーの検出とプロファイル操作"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import uuid
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from i18n import t

APP_NAME = "ModpackSetup"
LOADERS = {"fabric": "Fabric", "quilt": "Quilt", "neoforge": "NeoForge", "forge": "Forge"}
PACK_FILE = "pack.json"
MANIFEST = ".modpacksetup.json"
LIMIT_FILES = 5000
LIMIT_BYTES = 4 * 1024 ** 3


class PackError(Exception):
    """利用者にそのまま見せてよいエラー"""


def no_window():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


def data_dir():
    override = os.environ.get("MODPACKSETUP_HOME")
    if override:
        base = Path(override)
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / APP_NAME
    else:
        base = Path.home() / ".local" / "share" / APP_NAME
    base.mkdir(parents=True, exist_ok=True)
    return base


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return default
    except (OSError, ValueError):
        if default is not None:
            return default
        raise


def sha1_of(path):
    digest = hashlib.sha1()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


# ---------------------------------------------------------------- 設定

DEFAULTS = {
    "installed": [],
    # 一般
    "language": "auto", "after_play": "keep", "play_guide": True, "notify": True,
    # 表示
    "theme": "system", "accent": "mono", "motion": "full", "scale": 100, "renderer": "auto",
    "library_view": "grid", "library_sort": "recent", "window": [],
    # 導入
    "launcher_dir": "", "instances_dir": "", "memory_mb": 0, "game_language": "app", "add_server": True,
    "scan_downloads": True, "keep_old": True, "parallel": 4,
    # 更新
    "check_update": True, "last_check": "",
}
CHOICES = {
    "language": ("auto", "ja", "en", "ko", "zh-Hans", "zh-Hant"), "after_play": ("keep", "minimize", "close"),
    "theme": ("system", "light", "dark"), "accent": ("mono", "green", "blue", "red", "orange", "purple"),
    "motion": ("full", "less", "off"), "scale": (90, 100, 110, 125, 150), "renderer": ("auto", "software"),
    "library_view": ("grid", "list"), "library_sort": ("recent", "name", "installed"), "parallel": (1, 2, 4, 8),
}
KEEP_ON_RESET = ("installed", "window", "last_check")


class Settings:
    def __init__(self, path=None):
        self.path = Path(path) if path else data_dir() / "settings.json"
        self.data = json.loads(json.dumps(DEFAULTS))
        loaded = read_json(self.path, {})
        if isinstance(loaded, dict):
            self.data.update(loaded)
        for key, allowed in CHOICES.items():  # 知らない値が書かれていたら初期値に戻す
            if self.data[key] not in allowed:
                self.data[key] = DEFAULTS[key]

    def reset(self):
        """導入済みの一覧などは残して、設定だけを初期値に戻す"""
        kept = {key: self.data[key] for key in KEEP_ON_RESET}
        self.data = {**json.loads(json.dumps(DEFAULTS)), **kept}
        self.save()

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value

    def save(self):
        write_json(self.path, self.data)

    def record(self, pack_id):
        return next((r for r in self.data["installed"] if r.get("id") == pack_id), None)

    def put_record(self, record):
        self.data["installed"] = [r for r in self.data["installed"] if r.get("id") != record["id"]] + [record]
        self.save()

    def drop_record(self, pack_id):
        self.data["installed"] = [r for r in self.data["installed"] if r.get("id") != pack_id]
        self.save()


# ---------------------------------------------------------------- パック

@dataclass
class RemoteMod:
    file: str
    url: str
    sha1: str = ""
    sha512: str = ""


@dataclass
class Pack:
    name: str
    id: str
    minecraft: str
    loader: str
    loader_version: str
    root: Path
    memory_mb: int = 0
    pack_version: str = ""
    author: str = ""
    notes: str = ""
    server_name: str = ""
    server_address: str = ""
    icon: Path | None = None
    local_mods: list = field(default_factory=list)
    remote_mods: list = field(default_factory=list)
    temp: Path | None = None  # zip から開いたときの展開先（使い終わったら消す）
    content_dirs: list = field(default_factory=list)  # config などをコピーする元（空なら root）
    source_kind: str = "pack"  # pack / prism / mrpack

    @property
    def copy_roots(self):
        return self.content_dirs or [self.root]

    @property
    def loader_label(self):
        return f"{LOADERS[self.loader]} {self.loader_version}" if self.loader_version else t("loader_latest", name=LOADERS[self.loader])

    @property
    def folder_name(self):
        """ゲームフォルダの名前（日本語の名前はそのまま使い、Windows で使えない文字だけ除く）"""
        cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", self.name).strip(" .")
        return cleaned or self.id

    @property
    def mod_count(self):
        return len(self.local_mods) + len(self.remote_mods)

    @property
    def local_bytes(self):
        return sum(p.stat().st_size for p in self.local_mods)

    def cleanup(self):
        if self.temp and self.temp.exists():
            shutil.rmtree(self.temp, ignore_errors=True)
            self.temp = None


def slug(text):
    cleaned = re.sub(r"[^a-z0-9_-]+", "-", text.lower()).strip("-")
    return cleaned or "pack-" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]


def safe_name(name):
    """ファイル名だけを通す（フォルダ区切りや .. を含むものは弾く）"""
    return bool(name) and name == Path(name).name and name not in (".", "..") and not re.search(r'[<>:"/\\|?*\x00-\x1f]', name)


def _fix_zip_name(info):
    name = info.filename
    if not info.flag_bits & 0x800:  # UTF-8 の印がない zip は Windows の古い形式（日本語は cp932）
        try:
            name = name.encode("cp437").decode("cp932")
        except (UnicodeError, LookupError):
            pass
    return name


def extract_zip(zip_path, dest):
    dest = Path(dest).resolve()
    files = total = 0
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            name = _fix_zip_name(info).replace("\\", "/")
            parts = [p for p in name.split("/") if p not in ("", ".")]
            if not parts:
                continue
            if name.startswith("/") or ".." in parts or re.match(r"^[A-Za-z]:", parts[0]):
                raise PackError(t("e_zip_unsafe"))
            target = (dest.joinpath(*parts)).resolve()
            if dest not in target.parents and target != dest:
                raise PackError(t("e_zip_unsafe"))
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            files += 1
            total += info.file_size
            if files > LIMIT_FILES or total > LIMIT_BYTES:
                raise PackError(t("e_zip_huge"))
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)


PACK_NAMES = ("pack.json", "pack.json.txt", "pack.json.json", "pack.txt")
MARKERS = ("mmc-pack.json", "modrinth.index.json")
SKIP_DIRS = {"__macosx", "mods", "config", "resourcepacks", "shaderpacks", "saves", ".git",
             "minecraft", ".minecraft", "overrides", "client-overrides", "libraries", "patches"}


def pack_file_in(folder):
    """フォルダ直下の pack.json を探す（大文字小文字、メモ帳で付く .txt も許す）"""
    try:
        files = {c.name.lower(): c for c in Path(folder).iterdir() if c.is_file()}
    except OSError:
        return None
    for name in PACK_NAMES:
        if name in files:
            return files[name]
    return None


def is_curseforge_export(folder):
    path = Path(folder) / "manifest.json"
    if not path.is_file():
        return False
    try:
        return json.loads(path.read_text(encoding="utf-8-sig")).get("manifestType") == "minecraftModpack"
    except (OSError, ValueError, AttributeError):
        return False


def pack_kind(folder):
    """そのフォルダが何の形式か（pack.json / Prism・MultiMC の書き出し / Modrinth の .mrpack）"""
    folder = Path(folder)
    if pack_file_in(folder):
        return "pack"
    if (folder / "mmc-pack.json").is_file():
        return "prism"
    if (folder / "modrinth.index.json").is_file():
        return "mrpack"
    if is_curseforge_export(folder):
        return "curseforge"
    return None


def find_pack_root(folder, depth=4):
    """共有の入っているフォルダを、浅いところから順に探す"""
    level = [Path(folder)]
    seen_mods = seen_curseforge = False
    for _ in range(depth + 1):
        found = []
        for d in level:
            kind = pack_kind(d)
            if kind == "curseforge":
                seen_curseforge = True
            elif kind:
                found.append(d)
        if len(found) == 1:
            return found[0]
        if len(found) > 1:
            names = "、".join(f.name for f in found[:3])
            raise PackError(t("e_many_packs", names=names))
        if seen_curseforge:
            raise PackError(t("e_curseforge"))
        nxt = []
        for d in level:
            try:
                for c in d.iterdir():
                    if c.is_dir():
                        if c.name.lower() == "mods":
                            seen_mods = True
                        if c.name.lower() not in SKIP_DIRS and not c.name.startswith("."):
                            nxt.append(c)
            except OSError:
                pass
        if not nxt:
            break
        level = nxt[:200]
    game = find_game_dir(folder)
    if game is not None:
        return game
    if seen_mods or Path(folder).name.lower() == "mods":
        raise PackError(t("e_mods_only"))
    raise PackError(t("e_no_pack"))


def game_dir_of(folder):
    """MOD の入ったゲームフォルダ（mods の親）を返す。無ければ None"""
    folder = Path(folder)
    if folder.name.lower() == "mods" and _jars(folder):
        return folder.parent
    for name in ("minecraft", ".minecraft", ""):
        game = folder / name if name else folder
        if _jars(game / "mods"):
            return game
    return None


def find_game_dir(folder, depth=3):
    """pack.json などが無いとき、mods フォルダの入った場所を浅いところから探す"""
    level = [Path(folder)]
    for _ in range(depth + 1):
        found = [d for d in level if game_dir_of(d) is not None]
        if len(found) == 1:
            return found[0]
        if len(found) > 1:
            return None
        nxt = []
        for d in level:
            try:
                nxt += [c for c in d.iterdir() if c.is_dir() and c.name.lower() not in SKIP_DIRS and not c.name.startswith(".")]
            except OSError:
                pass
        if not nxt:
            break
        level = nxt[:200]
    return None


JAR_LOADER_FILES = (("META-INF/neoforge.mods.toml", "neoforge"), ("quilt.mod.json", "quilt"),
                    ("fabric.mod.json", "fabric"), ("META-INF/mods.toml", "forge"))
MC_IN_NAME = re.compile(r"(?<![\d.])(1\.(?:1[2-9]|2\d)(?:\.\d{1,2})?|2[5-9]\.\d{1,2}(?:\.\d{1,2})?)(?![\d.]*\d)")


def guess_versions(game):
    """MOD の情報から、Minecraft のバージョンとローダーを読み取る"""
    from collections import Counter
    mcs, loaders = Counter(), Counter()
    index = Path(game) / "mods" / ".index"
    if index.is_dir():
        for toml in list(index.glob("*.pw.toml"))[:500]:
            try:
                text = toml.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for key, counter in (("x-prismlauncher-mc-versions", mcs), ("x-prismlauncher-loaders", loaders)):
                m = re.search(key + r"\s*=\s*\[([^\]]*)\]", text)
                if m:
                    values = re.findall(r"['\"]([^'\"]+)['\"]", m.group(1))
                    if len(values) == 1:
                        counter[values[0].lower()] += 1
    jars = _jars(Path(game) / "mods")
    if not loaders:
        for jar in jars[:150]:
            try:
                with zipfile.ZipFile(jar) as archive:
                    names = set(archive.namelist())
            except (OSError, zipfile.BadZipFile):
                continue
            for name, loader in JAR_LOADER_FILES:
                if name in names:
                    loaders[loader] += 1
                    break
    if not mcs:
        for jar in jars:
            found = set(MC_IN_NAME.findall(jar.name))
            for v in found:
                mcs[v] += 1
    loader = next((l for l, _ in loaders.most_common() if l in LOADERS), "")
    minecraft = mcs.most_common(1)[0][0] if mcs else ""
    return minecraft, loader


def parse_game_dir(root, name_hint=""):
    """バージョン情報の無い書き出し（mods フォルダだけなど）を、MOD の情報から読む"""
    game = game_dir_of(root)
    minecraft, loader = guess_versions(game)
    if not minecraft or not loader:
        raise PackError(t("e_cannot_guess"))
    minecraft = _check_minecraft(minecraft)
    name = (name_hint or (root.name if root.name.lower() not in ("mods", "minecraft", ".minecraft") else "") or "Modpack").strip()[:80]
    icon = game / "icon.png" if (game / "icon.png").is_file() else None
    return Pack(name=name, id=slug(name), minecraft=minecraft, loader=loader, loader_version="", root=Path(root),
                notes=t("guessed_note"),
                server_name=name, icon=icon, local_mods=_jars(game / "mods"), content_dirs=[game], source_kind="gamedir")


def _jars(folder):
    folder = Path(folder)
    if not folder.is_dir():
        return []
    return sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".jar" and safe_name(p.name)),
                  key=lambda p: p.name.lower())


def _clean_version(value, label):
    value = str(value or "").strip()
    if value and not re.fullmatch(r"[\w.+\-]+", value):
        raise PackError(t("e_bad_version", name=label))
    return value


def _check_minecraft(value):
    value = str(value or "").strip()
    if not re.fullmatch(r"\d+\.\d+(\.\d+)?", value):
        raise PackError(t("e_bad_minecraft", value=value or "—"))
    return value


PRISM_LOADERS = {"net.neoforged": "neoforge", "net.fabricmc.fabric-loader": "fabric",
                 "org.quiltmc.quilt-loader": "quilt", "net.minecraftforge": "forge"}


def _read_cfg(path):
    values = {}
    try:
        for line in Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines():
            if "=" in line and not line.startswith(("[", "#", ";")):
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip()
    except OSError:
        pass
    return values


def parse_prism(root):
    """Prism Launcher / MultiMC の「インスタンスの書き出し」を読む（MOD 本体入り）"""
    root = Path(root)
    try:
        components = json.loads((root / "mmc-pack.json").read_text(encoding="utf-8-sig")).get("components") or []
    except (OSError, ValueError, AttributeError):
        raise PackError(t("e_unreadable", name="mmc-pack.json"))
    minecraft, loader, loader_version = "", "", ""
    for comp in components:
        if not isinstance(comp, dict):
            continue
        uid = comp.get("uid")
        version = comp.get("version") or comp.get("cachedVersion") or ""
        if uid == "net.minecraft":
            minecraft = version
        elif uid in PRISM_LOADERS:
            loader, loader_version = PRISM_LOADERS[uid], version
    minecraft = _check_minecraft(minecraft)
    if not loader:
        raise PackError(t("e_no_loader"))
    loader_version = _clean_version(loader_version, LOADERS[loader])
    if loader in ("neoforge", "forge") and not loader_version:
        raise PackError(t("e_no_loader_version", name=LOADERS[loader]))
    cfg = _read_cfg(root / "instance.cfg")
    name = (cfg.get("name") or root.name).strip()[:80] or "Modpack"
    game = next((root / d for d in ("minecraft", ".minecraft") if (root / d).is_dir()), None)
    if game is None:
        raise PackError(t("e_prism_no_mods"))
    local = _jars(game / "mods")
    if not local:
        raise PackError(t("e_prism_no_mods"))
    memory = 0
    try:
        value = int(cfg.get("MaxMemAlloc") or 0)
        memory = value if cfg.get("OverrideMemory", "true").lower() == "true" and 1024 <= value <= 65536 else 0
    except ValueError:
        pass
    icon = next((p for p in (root / "icon.png", game / "icon.png") if p.is_file()), None)
    return Pack(name=name, id=slug(name), minecraft=minecraft, loader=loader, loader_version=loader_version, root=root,
                memory_mb=memory, notes=str(cfg.get("notes") or "")[:400], server_name=name, icon=icon,
                local_mods=local, content_dirs=[game], source_kind="prism")


MRPACK_LOADERS = {"neoforge": "neoforge", "fabric-loader": "fabric", "quilt-loader": "quilt", "forge": "forge"}


def parse_mrpack(root):
    """Modrinth の .mrpack を読む（MOD は Modrinth などからダウンロード）"""
    root = Path(root)
    try:
        raw = json.loads((root / "modrinth.index.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        raise PackError(t("e_unreadable", name="modrinth.index.json"))
    if not isinstance(raw, dict) or raw.get("game", "minecraft") != "minecraft":
        raise PackError(t("e_not_minecraft"))
    deps = raw.get("dependencies") or {}
    minecraft = _check_minecraft(deps.get("minecraft"))
    loader = loader_version = ""
    for key, value in deps.items():
        if key in MRPACK_LOADERS:
            loader, loader_version = MRPACK_LOADERS[key], _clean_version(value, key)
    if not loader:
        raise PackError(t("e_no_loader"))
    dirs = [d for d in (root / "overrides", root / "client-overrides") if d.is_dir()]
    local = []
    for d in dirs:
        local += _jars(d / "mods")
    local_names = {p.name.lower() for p in local}
    remote = []
    for entry in raw.get("files") or []:
        if not isinstance(entry, dict):
            continue
        path = str(entry.get("path") or "").replace("\\", "/")
        parts = path.split("/")
        if len(parts) != 2 or parts[0] != "mods" or not safe_name(parts[1]) or not parts[1].lower().endswith(".jar"):
            continue  # MOD 以外（リソースパックなど）は今は扱わない
        if (entry.get("env") or {}).get("client") == "unsupported" or parts[1].lower() in local_names:
            continue
        urls = [u for u in entry.get("downloads") or [] if str(u).lower().startswith("https://")]
        hashes = entry.get("hashes") or {}
        if not urls:
            raise PackError(t("e_no_url", name=parts[1]))
        remote.append(RemoteMod(parts[1], urls[0], str(hashes.get("sha1") or "").lower(), str(hashes.get("sha512") or "").lower()))
    if not local and not remote:
        raise PackError(t("e_no_mods"))
    name = str(raw.get("name") or root.name).strip()[:80] or "Modpack"
    return Pack(name=name, id=slug(name), minecraft=minecraft, loader=loader, loader_version=loader_version, root=root,
                pack_version=str(raw.get("versionId") or "")[:20], notes=str(raw.get("summary") or "")[:400],
                server_name=name, local_mods=local, remote_mods=remote, content_dirs=dirs, source_kind="mrpack")


def _text(value, label, limit=80):
    if not isinstance(value, str) or not value.strip():
        raise PackError(t("e_json_empty", name=label))
    return value.strip()[:limit]


def load_pack(source, temp_root=None):
    """共有フォルダ・zip・pack.json のどれからでも読み込む"""
    source = Path(source)
    temp = None
    if not source.exists():
        raise PackError(t("e_missing_path"))
    hint = source.stem if source.is_file() else source.name
    if source.is_file() and source.suffix.lower() in (".zip", ".mrpack"):
        temp = Path(temp_root or data_dir() / "tmp") / uuid.uuid4().hex[:8]
        temp.mkdir(parents=True, exist_ok=True)
        try:
            extract_zip(source, temp)
        except zipfile.BadZipFile:
            shutil.rmtree(temp, ignore_errors=True)
            raise PackError(t("e_zip_broken"))
        except Exception:
            shutil.rmtree(temp, ignore_errors=True)
            raise
        folder = temp
    elif source.is_file():
        folder = source.parent
        if source.name.lower() not in PACK_NAMES + MARKERS:
            raise PackError(t("e_wrong_file"))
    else:
        folder = source
    try:
        root = find_pack_root(folder)
        kind = pack_kind(root)
        if kind == "prism":
            pack = parse_prism(root)
        elif kind == "mrpack":
            pack = parse_mrpack(root)
        elif kind == "pack":
            pack = parse_pack(root)
        else:
            pack = parse_game_dir(root, "" if hint.lower() in ("mods", "minecraft", ".minecraft") else hint)
    except Exception:
        if temp:
            shutil.rmtree(temp, ignore_errors=True)
        raise
    pack.temp = temp
    return pack


def parse_pack(root):
    root = Path(root)
    try:
        raw = json.loads((pack_file_in(root) or root / PACK_FILE).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        raise PackError(t("e_unreadable", name="pack.json"))
    if not isinstance(raw, dict):
        raise PackError(t("e_unreadable", name="pack.json"))
    name = _text(raw.get("name"), "name")
    minecraft = _text(raw.get("minecraft"), "minecraft", 20)
    if not re.fullmatch(r"\d+\.\d+(\.\d+)?", minecraft):
        raise PackError(t("e_json_field", name="minecraft", value=minecraft, example="1.21.1"))
    loader = _text(raw.get("loader"), "loader", 20).lower()
    if loader not in LOADERS:
        raise PackError(t("e_json_field", name="loader", value=loader, example="fabric / quilt / neoforge / forge"))
    loader_version = str(raw.get("loaderVersion") or "").strip()
    if loader in ("neoforge", "forge") and not loader_version:
        raise PackError(t("e_json_field", name="loaderVersion", value="", example="21.1.268"))
    if loader_version and not re.fullmatch(r"[\w.+\-]+", loader_version):
        raise PackError(t("e_bad_version", name="loaderVersion"))
    pack_id = slug(str(raw.get("id") or name))
    server = raw.get("server") if isinstance(raw.get("server"), dict) else {}
    address = str(server.get("address") or "").strip()
    if address and not re.fullmatch(r"[A-Za-z0-9.\-_\[\]:]+", address):
        raise PackError(t("e_json_field", name="server.address", value="", example="mc.example.com:25565"))
    memory = raw.get("memoryMb") or 0
    memory = int(memory) if isinstance(memory, (int, float)) and 1024 <= memory <= 65536 else 0

    mods_dir = root / "mods"
    local = []
    if mods_dir.is_dir():
        local = sorted((p for p in mods_dir.iterdir() if p.is_file() and p.suffix.lower() == ".jar" and safe_name(p.name)),
                       key=lambda p: p.name.lower())
    local_names = {p.name.lower() for p in local}
    remote = []
    for entry in raw.get("mods") or []:
        if not isinstance(entry, dict):
            raise PackError(t("e_unreadable", name="pack.json (mods)"))
        file, url = str(entry.get("file") or ""), str(entry.get("url") or "")
        if not safe_name(file) or not file.lower().endswith(".jar"):
            raise PackError(t("e_json_field", name="mods.file", value=file, example="example-1.0.jar"))
        if not url.lower().startswith("https://"):
            raise PackError(t("e_json_field", name=f"mods.url ({file})", value="", example="https://…"))
        if file.lower() in local_names:
            continue  # フォルダの中に実物があれば、そちらを使う
        remote.append(RemoteMod(file, url, str(entry.get("sha1") or "").lower(), str(entry.get("sha512") or "").lower()))
    if not local and not remote:
        raise PackError(t("e_no_mods"))

    icon = root / "icon.png"
    return Pack(name=name, id=pack_id, minecraft=minecraft, loader=loader, loader_version=loader_version, root=root,
                memory_mb=memory, pack_version=str(raw.get("packVersion") or "")[:20],
                author=str(raw.get("author") or "")[:60], notes=str(raw.get("notes") or "")[:400],
                server_name=str(server.get("name") or name)[:60], server_address=address,
                icon=icon if icon.is_file() else None, local_mods=local, remote_mods=remote)


# ---------------------------------------------------------------- ランチャー

def valid_launcher_dir(path):
    return bool(path) and (Path(path) / "launcher_profiles.json").is_file()


def launcher_candidates():
    found = []
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        if appdata:
            found.append(Path(appdata) / ".minecraft")
        # 起動中のランチャーが --workDir 付きで開かれていれば、その場所を見る
        try:
            out = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "Get-CimInstance Win32_Process -Filter \"Name='MinecraftLauncher.exe'\" | ForEach-Object { $_.CommandLine }"],
                capture_output=True, text=True, timeout=8, creationflags=no_window()).stdout
            for match in re.finditer(r'--workDir\s+("([^"]+)"|(\S+))', out):
                found.insert(0, Path(match.group(2) or match.group(3)))
        except (OSError, subprocess.SubprocessError):
            pass
    elif sys.platform == "darwin":
        found.append(Path.home() / "Library" / "Application Support" / "minecraft")
    else:
        found.append(Path.home() / ".minecraft")
    return found


def detect_launcher_dir():
    for candidate in launcher_candidates():
        if valid_launcher_dir(candidate):
            return candidate
    return None


def launcher_running():
    if sys.platform != "win32":
        return False
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq MinecraftLauncher.exe", "/NH"], capture_output=True,
                             text=True, timeout=8, creationflags=no_window()).stdout
        return "MinecraftLauncher.exe" in out
    except (OSError, subprocess.SubprocessError):
        return False


def default_instances_dir(launcher_dir):
    return Path(launcher_dir) / "modpacks"


def profile_key(pack_id):
    return f"modpacksetup-{pack_id}"


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _profiles_path(launcher_dir):
    return Path(launcher_dir) / "launcher_profiles.json"


def _load_profiles(launcher_dir):
    path = _profiles_path(launcher_dir)
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise PackError(t("e_profiles_missing"))
    except ValueError:
        raise PackError(t("e_profiles_broken"))
    if not isinstance(data, dict):
        raise PackError(t("e_profiles_broken"))
    return data


def backup_profiles(launcher_dir):
    src = _profiles_path(launcher_dir)
    dst = src.with_name("launcher_profiles.json.modpacksetup.bak")
    if src.is_file():
        shutil.copy2(src, dst)


_profile_lock = threading.RLock()  # 導入の途中に「遊ぶ」を押しても、片方の変更が消えないように


def locked(function):
    def run(*args, **kwargs):
        with _profile_lock:
            return function(*args, **kwargs)
    return run


@locked
def set_profile(launcher_dir, key, profile):
    data = _load_profiles(launcher_dir)
    profiles = data.setdefault("profiles", {})
    old = profiles.get(key, {})
    profile = {**old, **profile}
    profile.setdefault("created", now_iso())
    profiles[key] = profile
    write_json(_profiles_path(launcher_dir), data)


@locked
def remove_profile(launcher_dir, key):
    data = _load_profiles(launcher_dir)
    if data.get("profiles", {}).pop(key, None) is not None:
        write_json(_profiles_path(launcher_dir), data)
        return True
    return False


def get_profile(launcher_dir, key):
    try:
        profile = _load_profiles(launcher_dir).get("profiles", {}).get(key)
    except PackError:
        return None
    return profile if isinstance(profile, dict) else None


@locked
def touch_profile(launcher_dir, key):
    """最後に使った日時を今にする（ランチャーの一覧で一番上に来る）"""
    data = _load_profiles(launcher_dir)
    profile = data.get("profiles", {}).get(key)
    if not isinstance(profile, dict):
        raise PackError(t("e_profile_gone"))
    profile["lastUsed"] = now_iso()
    write_json(_profiles_path(launcher_dir), data)


def has_profile(launcher_dir, key):
    try:
        return key in _load_profiles(launcher_dir).get("profiles", {})
    except PackError:
        return False


JAVA_ARGS = ("-Xmx{mb}M -XX:+UnlockExperimentalVMOptions -XX:+UseG1GC -XX:G1NewSizePercent=20 "
             "-XX:G1ReservePercent=20 -XX:MaxGCPauseMillis=50 -XX:G1HeapRegionSize=32M")


def java_args(memory_mb):
    return JAVA_ARGS.format(mb=memory_mb)


def memory_of(profile):
    """起動構成に書かれている最大メモリ（MB）。書かれていなければ 0"""
    m = re.search(r"-Xmx(\d+)([mMgG])", str((profile or {}).get("javaArgs") or ""))
    return int(m.group(1)) * (1024 if m.group(2) in "gG" else 1) if m else 0


@locked
def set_memory(launcher_dir, key, memory_mb):
    """最大メモリだけを書きかえる（利用者が足したほかの引数は残す）"""
    data = _load_profiles(launcher_dir)
    profile = data.get("profiles", {}).get(key)
    if not isinstance(profile, dict):
        raise PackError(t("e_profile_gone"))
    args, count = re.subn(r"-Xmx\d+[mMgG]?", f"-Xmx{int(memory_mb)}M", str(profile.get("javaArgs") or ""), count=1)
    profile["javaArgs"] = args if count else java_args(memory_mb)
    write_json(_profiles_path(launcher_dir), data)


# ---------------------------------------------------------------- 受け取った共有を探す

def looks_like_share(path):
    """zip の目次だけを見て、共有らしいかを調べる（中身は展開しない）"""
    path = Path(path)
    if path.suffix.lower() == ".mrpack":
        return True
    try:
        with zipfile.ZipFile(path) as archive:
            names = [n.replace("\\", "/").lower() for n in archive.namelist()[:20000]]
    except (OSError, zipfile.BadZipFile, ValueError):
        return False
    for name in names:
        base = name.rsplit("/", 1)[-1]
        if name.count("/") <= 3 and (base in PACK_NAMES or base in MARKERS):
            return True
    return any(re.search(r"(^|/)mods/[^/]+\.jar$", n) for n in names)


def downloads_dir():
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
                value, _ = winreg.QueryValueEx(key, "{374DE290-123F-4565-9164-39C4925E467B}")
                return Path(os.path.expandvars(value))
        except OSError:
            pass
    return Path.home() / "Downloads"


def find_shares(folder, limit=3, days=60):
    """フォルダの直下から、最近の共有を新しい順に返す"""
    import time
    try:
        files = [p for p in Path(folder).iterdir() if p.suffix.lower() in (".zip", ".mrpack") and p.is_file()]
        files = sorted(((p.stat().st_mtime, p) for p in files), reverse=True, key=lambda x: x[0])
    except OSError:
        return []
    found = []
    for mtime, path in files[:40]:
        if time.time() - mtime > days * 86400 or len(found) >= limit:
            break
        if looks_like_share(path):
            found.append(path)
    return found


# ---------------------------------------------------------------- ログ

LOG_LIMIT = 512 * 1024
PROBLEM = re.compile(r"\b(ERROR|FATAL|SEVERE|WARN(ING)?)\b|Exception|Caused by:|Unrecognized|Could not|Error:|\tat |---- Minecraft Crash Report", re.I)


def read_tail(path, limit=LOG_LIMIT):
    """ログの最後のほうを読む（大きいファイルは後ろだけ）。無ければ None"""
    path = Path(path)
    try:
        size = path.stat().st_size
        with open(path, "rb") as f:
            if size > limit:
                f.seek(size - limit)
            data = f.read()
    except OSError:
        return None
    for enc in ("utf-8", "cp932"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = data.decode("utf-8", "replace")
    if size > limit:
        text = t("log_truncated") + "\n" + text.split("\n", 1)[-1]
    return text.replace("\r\n", "\n")


LAUNCHER_PROBLEM = re.compile(r"MinecraftJavaLoggingContext.*\b(Error|Fatal|Warn)\b|Unrecognized|Could not|exit code|Exception")


def problems_only(text, launcher=False):
    """エラー・警告と、その続きのスタックトレースだけを残す（ランチャーは雑音が多いので、ゲーム起動の失敗に絞る）"""
    pattern = LAUNCHER_PROBLEM if launcher else PROBLEM
    out, keep = [], False
    for line in text.splitlines():
        if pattern.search(line):
            out.append(line)
            keep = True
        elif keep and (line.startswith(("\t", "    ", "Caused by", "...")) or not line.strip()):
            if line.strip():
                out.append(line)
        else:
            keep = False
    return "\n".join(out)


def newest(folder, pattern):
    try:
        files = [p for p in Path(folder).glob(pattern) if p.is_file()]
    except OSError:
        return None
    return max(files, key=lambda p: p.stat().st_mtime, default=None)


def log_sources(launcher_dir, game_dir):
    """ログの種類ごとの場所。(種類, パス or None)"""
    game = Path(game_dir) if game_dir else None
    crash = None
    if game:
        crashes = [p for p in (newest(game / "crash-reports", "*.txt"), newest(game, "hs_err_pid*.log")) if p]
        crash = max(crashes, key=lambda p: p.stat().st_mtime, default=None)
    return [
        ("game", game / "logs" / "latest.log" if game else None),
        ("crash", crash),
        ("launcher", Path(launcher_dir) / "launcher_log.txt" if launcher_dir else None),
        ("app", data_dir() / "logs" / "install.log"),
    ]


def log_level(line):
    """1行の重さ。2=エラー、1=警告、0=ふつう"""
    if re.search(r"\b(ERROR|FATAL|SEVERE)\b|Exception|Caused by:|Unrecognized|Could not|^\s+at |^\s*Error:", line):
        return 2
    return 1 if re.search(r"\bWARN(ING)?\b", line) else 0
