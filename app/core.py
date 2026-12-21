"""設定、共有フォルダ（パック）の読み込み、ランチャーの検出とプロファイル操作"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

APP_NAME = "ModpackSetup"
LOADERS = {"fabric": "Fabric", "quilt": "Quilt", "neoforge": "NeoForge", "forge": "Forge"}
PACK_FILE = "pack.json"
MANIFEST = ".modpacksetup.json"
LIMIT_FILES = 5000
LIMIT_BYTES = 4 * 1024 ** 3


class PackError(Exception):
    """利用者に見せてよい日本語のエラー"""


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

DEFAULTS = {"theme": "light", "launcher_dir": "", "instances_dir": "", "check_update": True, "installed": []}


class Settings:
    def __init__(self, path=None):
        self.path = Path(path) if path else data_dir() / "settings.json"
        self.data = json.loads(json.dumps(DEFAULTS))
        loaded = read_json(self.path, {})
        if isinstance(loaded, dict):
            self.data.update(loaded)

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

    @property
    def loader_label(self):
        return f"{LOADERS[self.loader]} {self.loader_version}".strip()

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
                raise PackError("zip の中に、安全でないパスが入っています。")
            target = (dest.joinpath(*parts)).resolve()
            if dest not in target.parents and target != dest:
                raise PackError("zip の中に、安全でないパスが入っています。")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            files += 1
            total += info.file_size
            if files > LIMIT_FILES or total > LIMIT_BYTES:
                raise PackError("zip が大きすぎるか、ファイルが多すぎます。")
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)


PACK_NAMES = ("pack.json", "pack.json.txt", "pack.json.json", "pack.txt")
SKIP_DIRS = {"__macosx", "mods", "config", "resourcepacks", "shaderpacks", "saves", ".git"}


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


def find_pack_root(folder, depth=4):
    """pack.json のあるフォルダを、浅いところから順に探す"""
    level = [Path(folder)]
    seen_mods = False
    for _ in range(depth + 1):
        found = [f for f in (pack_file_in(d) for d in level) if f]
        if len(found) == 1:
            return found[0].parent
        if len(found) > 1:
            names = "、".join(f.parent.name for f in found[:3])
            raise PackError(f"pack.json が複数あります（{names}）。共有フォルダを1つだけ選んでください。")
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
    if seen_mods or Path(folder).name.lower() == "mods":
        raise PackError("mods フォルダはありますが、pack.json がありません。共有をくれた人に、pack.json も入れてもらってください。")
    raise PackError("pack.json が見つかりません。受け取った共有フォルダ（または zip）をそのまま選んでいるか確認してください。")


def _text(value, label, limit=80):
    if not isinstance(value, str) or not value.strip():
        raise PackError(f"pack.json の「{label}」が空です。")
    return value.strip()[:limit]


def load_pack(source, temp_root=None):
    """共有フォルダ・zip・pack.json のどれからでも読み込む"""
    source = Path(source)
    temp = None
    if not source.exists():
        raise PackError("選んだ場所が見つかりません。")
    if source.is_file() and source.suffix.lower() == ".zip":
        temp = Path(temp_root or data_dir() / "tmp") / uuid.uuid4().hex[:8]
        temp.mkdir(parents=True, exist_ok=True)
        try:
            extract_zip(source, temp)
        except zipfile.BadZipFile:
            shutil.rmtree(temp, ignore_errors=True)
            raise PackError("zip を開けませんでした。ファイルが壊れていないか確認してください。")
        except Exception:
            shutil.rmtree(temp, ignore_errors=True)
            raise
        folder = temp
    elif source.is_file():
        folder = source.parent
        if source.name.lower() not in PACK_NAMES:
            raise PackError("フォルダ、zip、または pack.json を選んでください。")
    else:
        folder = source
    try:
        root = find_pack_root(folder)
        pack = parse_pack(root)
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
        raise PackError("pack.json を読めませんでした（書き方が壊れているかもしれません）。")
    if not isinstance(raw, dict):
        raise PackError("pack.json の書き方が正しくありません。")
    name = _text(raw.get("name"), "name")
    minecraft = _text(raw.get("minecraft"), "minecraft", 20)
    if not re.fullmatch(r"\d+\.\d+(\.\d+)?", minecraft):
        raise PackError(f"pack.json の minecraft「{minecraft}」は、1.21.1 のような形で書いてください。")
    loader = _text(raw.get("loader"), "loader", 20).lower()
    if loader not in LOADERS:
        raise PackError("pack.json の loader は fabric / quilt / neoforge / forge のどれかにしてください。")
    loader_version = str(raw.get("loaderVersion") or "").strip()
    if loader in ("neoforge", "forge") and not loader_version:
        raise PackError(f"{LOADERS[loader]} は loaderVersion（例 21.1.268）が必要です。")
    if loader_version and not re.fullmatch(r"[\w.+\-]+", loader_version):
        raise PackError("pack.json の loaderVersion に使えない文字が入っています。")
    pack_id = slug(str(raw.get("id") or name))
    server = raw.get("server") if isinstance(raw.get("server"), dict) else {}
    address = str(server.get("address") or "").strip()
    if address and not re.fullmatch(r"[A-Za-z0-9.\-_\[\]:]+", address):
        raise PackError("pack.json の server.address に使えない文字が入っています。")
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
            raise PackError("pack.json の mods の書き方が正しくありません。")
        file, url = str(entry.get("file") or ""), str(entry.get("url") or "")
        if not safe_name(file) or not file.lower().endswith(".jar"):
            raise PackError(f"pack.json の mods に、使えないファイル名があります: {file or '(空)'}")
        if not url.lower().startswith("https://"):
            raise PackError(f"pack.json の mods「{file}」の url は https:// から始めてください。")
        if file.lower() in local_names:
            continue  # フォルダの中に実物があれば、そちらを使う
        remote.append(RemoteMod(file, url, str(entry.get("sha1") or "").lower(), str(entry.get("sha512") or "").lower()))
    if not local and not remote:
        raise PackError("MOD が1つも入っていません（mods フォルダに .jar を入れるか、pack.json の mods に書いてください）。")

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
        raise PackError("ランチャーの設定ファイル（launcher_profiles.json）が見つかりません。Minecraft Launcher を一度起動してから、もう一度お試しください。")
    except ValueError:
        raise PackError("ランチャーの設定ファイル（launcher_profiles.json）が壊れています。ランチャーを一度起動し直してください。")
    if not isinstance(data, dict):
        raise PackError("ランチャーの設定ファイルの形式が想定と違います。")
    return data


def backup_profiles(launcher_dir):
    src = _profiles_path(launcher_dir)
    dst = src.with_name("launcher_profiles.json.modpacksetup.bak")
    if src.is_file():
        shutil.copy2(src, dst)


def set_profile(launcher_dir, key, profile):
    data = _load_profiles(launcher_dir)
    profiles = data.setdefault("profiles", {})
    old = profiles.get(key, {})
    profile = {**old, **profile}
    profile.setdefault("created", now_iso())
    profiles[key] = profile
    write_json(_profiles_path(launcher_dir), data)


def remove_profile(launcher_dir, key):
    data = _load_profiles(launcher_dir)
    if data.get("profiles", {}).pop(key, None) is not None:
        write_json(_profiles_path(launcher_dir), data)
        return True
    return False


def has_profile(launcher_dir, key):
    try:
        return key in _load_profiles(launcher_dir).get("profiles", {})
    except PackError:
        return False


JAVA_ARGS = ("-Xmx{mb}M -XX:+UnlockExperimentalVMOptions -XX:+UseG1GC -XX:G1NewSizePercent=20 "
             "-XX:G1ReservedPercent=20 -XX:MaxGCPauseMillis=50 -XX:G1HeapRegionSize=32M")


def java_args(memory_mb):
    return JAVA_ARGS.format(mb=memory_mb)
