"""Java の用意と、Fabric / Quilt / NeoForge / Forge の導入"""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import platform
from pathlib import Path

import net
from i18n import t
from core import LOADERS, PackError, data_dir, extract_zip, no_window

META = {"fabric": "https://meta.fabricmc.net/v2/versions/loader",
        "quilt": "https://meta.quiltmc.org/v3/versions/loader"}


def mc_tuple(version):
    return tuple(int(p) for p in version.split("."))


def java_needed(mc):
    """ローダーの導入ツールを動かすのに必要な Java の版（目安）"""
    t = mc_tuple(mc)
    if t >= (26, 1):
        return 25
    if t >= (1, 20, 5):
        return 21
    return 17


_major_cache = {}


def java_major(path):
    path = str(path)
    if path not in _major_cache:
        major = None
        try:
            out = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=15,
                                 creationflags=no_window())
            match = re.search(r'version "(\d+)(?:\.(\d+))?', out.stderr + out.stdout)
            if match:
                major = int(match.group(2)) if match.group(1) == "1" and match.group(2) else int(match.group(1))
        except (OSError, subprocess.SubprocessError):
            pass
        _major_cache[path] = major
    return _major_cache[path]


def _java_names():
    return ("java.exe",) if sys.platform == "win32" else ("java",)


def java_candidates(launcher_dir=None):
    found = []
    roots = []
    if launcher_dir:
        roots.append(str(Path(launcher_dir) / "runtime" / "*" / "*" / "*"))
    roots.append(str(data_dir() / "java" / "*" / "*"))
    roots.append(str(data_dir() / "java" / "*"))
    for root in roots:
        for exe in _java_names():
            found += [Path(p) for p in glob.glob(os.path.join(root, "bin", exe))]
    home = os.environ.get("JAVA_HOME")
    if home:
        found += [Path(home) / "bin" / exe for exe in _java_names()]
    on_path = shutil.which("java")
    if on_path:
        found.append(Path(on_path))
    if sys.platform == "win32":
        for base in filter(None, (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"))):
            for vendor in ("Java", "Eclipse Adoptium", "Microsoft", "Zulu", "BellSoft", "Amazon Corretto", "Semeru"):
                found += [Path(p) for p in glob.glob(os.path.join(base, vendor, "*", "bin", "java.exe"))]
    return [p for p in dict.fromkeys(found) if p.is_file()]


def find_java(min_major, launcher_dir=None):
    for path in java_candidates(launcher_dir):
        major = java_major(path)
        if major and major >= min_major:
            return path
    return None


def download_jre(major, progress=None, cancel=None):
    if sys.platform != "win32":
        raise PackError(t("e_java_missing", n=major))
    arch = "aarch64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"
    url = f"https://api.adoptium.net/v3/binary/latest/{major}/ga/windows/{arch}/jre/hotspot/normal/eclipse"
    dest = data_dir() / "java" / str(major)
    tmp = Path(tempfile.mkdtemp(prefix="jre-"))
    try:
        zip_path = net.download(url, tmp / "jre.zip", progress=progress, cancel=cancel, timeout=120)
        if dest.exists():
            shutil.rmtree(dest, ignore_errors=True)
        extract_zip(zip_path, dest)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    found = [p for p in dest.glob("*/bin/java.exe")] + [p for p in dest.glob("bin/java.exe")]
    if not found:
        raise PackError(t("e_java_failed"))
    return found[0]


def ensure_java(min_major, launcher_dir, progress, cancel):
    path = find_java(min_major, launcher_dir)
    if path:
        return path
    progress(0.0, t("p_java", v=min_major))
    return download_jre(min_major, lambda f: progress(f, t("p_java", v=min_major)), cancel)


# ------------------------------------------------------------------ ローダー

def version_ids(launcher_dir):
    root = Path(launcher_dir) / "versions"
    return {p.name for p in root.iterdir() if p.is_dir()} if root.is_dir() else set()


def installed(launcher_dir, version_id):
    return (Path(launcher_dir) / "versions" / version_id / f"{version_id}.json").is_file()


def guess_id(pack):
    v = pack.loader_version
    if pack.loader == "neoforge":
        return f"neoforge-{v}"
    if pack.loader == "forge":
        return f"{pack.minecraft}-forge-{v}"
    return ""


def install_meta_loader(pack, launcher_dir, progress):
    """Fabric / Quilt：設定ファイルを置くだけ（足りないファイルは、ランチャーが初回の起動時に取ってくる）"""
    base = META[pack.loader]
    label = LOADERS[pack.loader]
    version = pack.loader_version
    try:
        if not version:
            listing = net.fetch_json(f"{base}/{pack.minecraft}")
            if not listing:
                raise PackError(t("e_loader_none", mc=pack.minecraft, name=label))
            stable = [e for e in listing if e.get("loader", {}).get("stable", True)]
            version = (stable or listing)[0]["loader"]["version"]
        progress(0.3, t("p_loader_get", name=label))
        raw = net.fetch_bytes(f"{base}/{pack.minecraft}/{version}/profile/json")
    except PackError:
        raise
    except Exception as error:
        if getattr(error, "code", None) == 404:
            raise PackError(t("e_loader_none", mc=pack.minecraft, name=f"{label} {version}"))
        raise PackError(net.explain(error))
    import json
    data = json.loads(raw)
    version_id = data["id"]
    folder = Path(launcher_dir) / "versions" / version_id
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{version_id}.json").write_bytes(raw)
    (folder / f"{version_id}.jar").touch()  # 公式の導入ツールも置く空のファイル
    progress(1.0, t("p_loader_done", name=label))
    return version_id


def installer_url(pack):
    v, mc = pack.loader_version, pack.minecraft
    if pack.loader == "neoforge":
        if mc_tuple(mc) < (1, 20, 2):
            raise PackError(t("e_neoforge_old"))
        return f"https://maven.neoforged.net/releases/net/neoforged/neoforge/{v}/neoforge-{v}-installer.jar"
    return f"https://maven.minecraftforge.net/net/minecraftforge/forge/{mc}-{v}/forge-{mc}-{v}-installer.jar"


def run_installer(java, jar, launcher_dir, cancel, log):
    """導入ツールを動かす。オプションの綴りが版で違うので、通らなかったら別の綴りでもう一度試す"""
    last = ""
    for flag in ("--installClient", "--install-client"):
        proc = subprocess.Popen([str(java), "-jar", str(jar), flag, str(launcher_dir)], cwd=str(Path(jar).parent),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                errors="replace", creationflags=no_window())
        lines = []
        reader = threading.Thread(target=lambda: [lines.append(l.rstrip()) for l in proc.stdout], daemon=True)
        reader.start()
        while True:
            try:
                proc.wait(timeout=1)
                break
            except subprocess.TimeoutExpired:
                if cancel.is_set():
                    proc.kill()
                    raise net.Cancelled()
        reader.join(5)
        text = "\n".join(lines)
        log(text)
        if proc.returncode == 0:
            return
        last = text
        if "not a recognized option" not in text and "is not a recognized" not in text and "Unrecognized" not in text:
            break
    tail = "\n".join(last.strip().splitlines()[-6:])
    raise PackError(t("e_loader_failed") + "\n" + tail)


def install_installer_loader(pack, launcher_dir, progress, cancel, log):
    version_id = guess_id(pack)
    label = LOADERS[pack.loader]
    if installed(launcher_dir, version_id):
        progress(1.0, t("p_loader_done", name=f"{label} {pack.loader_version}"))
        return version_id
    need = java_needed(pack.minecraft)
    java = ensure_java(need, launcher_dir, lambda f, t: progress(f * 0.3, t), cancel)
    tmp = Path(tempfile.mkdtemp(prefix="loader-"))
    try:
        url = installer_url(pack)
        jar = tmp / "installer.jar"
        sha1 = ""
        try:
            sha1 = net.fetch_bytes(url + ".sha1", timeout=20).decode("ascii", "ignore").strip().split()[0]
        except Exception:
            pass  # 照合用の値が取れなければ、そのまま使う
        try:
            net.download(url, jar, sha1=sha1, progress=lambda f: progress(0.3 + f * 0.2, t("p_loader_get", name=label)),
                         cancel=cancel, timeout=120)
        except net.Cancelled:
            raise
        except Exception as error:
            if getattr(error, "code", None) == 404:
                raise PackError(t("e_loader_none", mc=pack.minecraft, name=f"{label} {pack.loader_version}"))
            raise PackError(net.explain(error))
        before = version_ids(launcher_dir)
        progress(0.5, t("p_loader_install", name=label))
        run_installer(java, jar, launcher_dir, cancel, log)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if installed(launcher_dir, version_id):
        progress(1.0, t("p_loader_done", name=label))
        return version_id
    new = sorted(version_ids(launcher_dir) - before)
    keyword = pack.loader
    for name in new:
        if keyword in name.lower() and installed(launcher_dir, name):
            progress(1.0, t("p_loader_done", name=label))
            return name
    raise PackError(t("e_loader_lost", name=label))


NEOFORGE_METADATA = "https://maven.neoforged.net/releases/net/neoforged/neoforge/maven-metadata.xml"
FORGE_PROMOS = "https://files.minecraftforge.net/net/minecraftforge/forge/promotions_slim.json"


def _num(version):
    return tuple(int(x) for x in re.findall(r"\d+", version))


def neoforge_prefix(mc):
    parts = mc.split(".")
    if parts[0] == "1":  # 1.21.1 → 21.1.
        return f"{parts[1]}.{parts[2] if len(parts) > 2 else 0}."
    return mc + "."  # 26.1 のような新しい番号はそのまま


def resolve_loader_version(pack, log=lambda text: None):
    """ローダーのバージョンが書かれていないとき、その Minecraft 用の最新の安定版を調べる"""
    if pack.loader_version or pack.loader not in ("neoforge", "forge"):
        return
    try:
        if pack.loader == "neoforge":
            text = net.fetch_bytes(NEOFORGE_METADATA).decode("utf-8", "replace")
            prefix = neoforge_prefix(pack.minecraft)
            found = [v for v in re.findall(r"<version>([^<]+)</version>", text) if v.startswith(prefix)]
            stable = [v for v in found if not re.search(r"beta|alpha|rc", v, re.I)]
            choice = max(stable or found, key=_num, default="")
        else:
            promos = net.fetch_json(FORGE_PROMOS).get("promos", {})
            choice = promos.get(f"{pack.minecraft}-recommended") or promos.get(f"{pack.minecraft}-latest") or ""
    except PackError:
        raise
    except Exception as error:
        raise PackError(t("e_loader_lookup", name=LOADERS[pack.loader]) + "\n" + net.explain(error))
    if not choice:
        raise PackError(t("e_loader_none", mc=pack.minecraft, name=LOADERS[pack.loader]))
    pack.loader_version = choice
    log(f"loader: {pack.loader} {choice}")


def install_loader(pack, launcher_dir, progress, cancel, log=lambda text: None):
    resolve_loader_version(pack, log)
    if pack.loader in META:
        return install_meta_loader(pack, launcher_dir, progress)
    return install_installer_loader(pack, launcher_dir, progress, cancel, log)
