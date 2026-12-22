import hashlib
import http.server
import json
import os
import stat
import sys
import threading
import zipfile
from pathlib import Path

import pytest

import core
import install
import loaders
import nbt
import net
import updater


posix = pytest.mark.skipif(sys.platform == "win32", reason="シェルスクリプトで偽の Java を作るため")


def make_pack(root, jars=("a.jar", "b.jar"), **extra):
    root = Path(root)
    (root / "mods").mkdir(parents=True, exist_ok=True)
    for name in jars:
        (root / "mods" / name).write_bytes(name.encode() * 100)
    data = {"name": "自由世界 魔法使い", "minecraft": "1.21.1", "loader": "neoforge", "loaderVersion": "21.1.268",
            "server": {"name": "魔法使い", "address": "magic.oqiba.com"}}
    data.update(extra)
    (root / "pack.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return root


def make_launcher(path):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    (path / "launcher_profiles.json").write_text(json.dumps({"profiles": {"old": {"name": "x"}}, "settings": {"a": 1}}), encoding="utf-8")
    return path


class Never:
    def is_set(self):
        return False


# ---------------------------------------------------------------- パックの読み込み

def test_load_folder(tmp_path):
    pack = core.load_pack(make_pack(tmp_path / "p"))
    assert (pack.name, pack.minecraft, pack.loader, pack.loader_version) == ("自由世界 魔法使い", "1.21.1", "neoforge", "21.1.268")
    assert [p.name for p in pack.local_mods] == ["a.jar", "b.jar"]
    assert pack.id.startswith("pack-")  # 日本語だけの名前は、名前から作った短い番号になる
    assert pack.loader_label == "NeoForge 21.1.268"


def test_load_zip_with_top_folder_and_cleanup(tmp_path):
    src = make_pack(tmp_path / "src" / "my-pack")
    zpath = tmp_path / "share.zip"
    with zipfile.ZipFile(zpath, "w") as z:
        for f in src.rglob("*"):
            if f.is_file():
                z.write(f, Path("my-pack") / f.relative_to(src))
    pack = core.load_pack(zpath)
    assert pack.mod_count == 2 and pack.temp
    temp = pack.temp
    pack.cleanup()
    assert not temp.exists()


def test_zip_slip_rejected(tmp_path):
    zpath = tmp_path / "bad.zip"
    with zipfile.ZipFile(zpath, "w") as z:
        z.writestr("../evil.txt", "x")
    with pytest.raises(core.PackError):
        core.load_pack(zpath)
    assert not (tmp_path / "evil.txt").exists()


def test_zip_japanese_names_cp932(tmp_path):
    zpath = tmp_path / "jp.zip"
    info = zipfile.ZipInfo("パック/pack.json".encode("cp932").decode("cp437"))  # 古い形式の zip を真似る
    with zipfile.ZipFile(zpath, "w") as z:
        z.writestr(info, json.dumps({"name": "n", "minecraft": "1.21.1", "loader": "fabric"}))
        z.writestr(zipfile.ZipInfo("パック/mods/x.jar".encode("cp932").decode("cp437")), b"jar")
    pack = core.load_pack(zpath)
    assert pack.name == "n" and [p.name for p in pack.local_mods] == ["x.jar"]


@pytest.mark.parametrize("patch,word", [
    ({"minecraft": "abc"}, "minecraft"), ({"loader": "rift"}, "loader"), ({"loaderVersion": ""}, "loaderVersion"),
    ({"name": ""}, "name"), ({"server": {"address": "bad host!"}}, "address")])
def test_invalid_packs(tmp_path, patch, word):
    with pytest.raises(core.PackError) as e:
        core.load_pack(make_pack(tmp_path / "p", **patch))
    assert word in str(e.value)


def test_no_mods_and_bad_remote(tmp_path):
    with pytest.raises(core.PackError):
        core.load_pack(make_pack(tmp_path / "a", jars=()))
    with pytest.raises(core.PackError):
        core.load_pack(make_pack(tmp_path / "b", jars=(), **{"mods": [{"file": "../x.jar", "url": "https://e.com/x"}]}))
    with pytest.raises(core.PackError):
        core.load_pack(make_pack(tmp_path / "c", jars=(), **{"mods": [{"file": "x.jar", "url": "http://e.com/x"}]}))
    pack = core.load_pack(make_pack(tmp_path / "d", jars=("a.jar",), **{"mods": [
        {"file": "A.jar", "url": "https://e.com/a"}, {"file": "r.jar", "url": "https://e.com/r", "sha1": "AB"}]}))
    assert [m.file for m in pack.remote_mods] == ["r.jar"] and pack.remote_mods[0].sha1 == "ab"


def test_fabric_version_optional(tmp_path):
    pack = core.load_pack(make_pack(tmp_path / "p", loader="fabric", loaderVersion=""))
    assert pack.loader_version == ""


# ---------------------------------------------------------------- ランチャー

def test_profiles_roundtrip(tmp_path):
    launcher = make_launcher(tmp_path / "mc")
    core.backup_profiles(launcher)
    core.set_profile(launcher, "k", {"name": "N", "gameDir": "D"})
    data = json.loads((launcher / "launcher_profiles.json").read_text(encoding="utf-8"))
    assert data["profiles"]["k"]["name"] == "N" and "created" in data["profiles"]["k"]
    assert data["profiles"]["old"]["name"] == "x" and data["settings"] == {"a": 1}
    created = data["profiles"]["k"]["created"]
    core.set_profile(launcher, "k", {"name": "N2"})
    assert json.loads((launcher / "launcher_profiles.json").read_text(encoding="utf-8"))["profiles"]["k"]["created"] == created
    assert core.has_profile(launcher, "k") and core.remove_profile(launcher, "k") and not core.has_profile(launcher, "k")
    assert (launcher / "launcher_profiles.json.modpacksetup.bak").is_file()


def test_launcher_errors(tmp_path):
    with pytest.raises(core.PackError):
        core.set_profile(tmp_path, "k", {})
    (tmp_path / "launcher_profiles.json").write_text("{broken", encoding="utf-8")
    with pytest.raises(core.PackError):
        core.set_profile(tmp_path, "k", {})


def test_detect_launcher(tmp_path, monkeypatch):
    good = make_launcher(tmp_path / "good")
    monkeypatch.setattr(core, "launcher_candidates", lambda: [tmp_path / "none", good])
    assert core.detect_launcher_dir() == good
    monkeypatch.setattr(core, "launcher_candidates", lambda: [tmp_path / "none"])
    assert core.detect_launcher_dir() is None


# ---------------------------------------------------------------- MODの配置

def test_sync_local_update_and_remove(tmp_path):
    pack = core.load_pack(make_pack(tmp_path / "p"))
    game = tmp_path / "game"
    (game / "mods").mkdir(parents=True)
    (game / "mods" / "mine.jar").write_bytes(b"mine")  # 利用者が自分で入れたMOD
    stats = install.sync_mods(pack, game, lambda f, t: None, Never())
    assert stats == {"copied": 2, "downloaded": 0, "removed": 0, "extra": 1}
    assert install.sync_mods(pack, game, lambda f, t: None, Never())["copied"] == 0  # 2回目は何もしない
    (tmp_path / "p" / "mods" / "b.jar").unlink()  # 共有側から b を外す
    (tmp_path / "p" / "mods" / "a.jar").write_bytes(b"new")  # a を更新
    pack2 = core.load_pack(tmp_path / "p")
    stats = install.sync_mods(pack2, game, lambda f, t: None, Never())
    assert stats["removed"] == 1 and stats["copied"] == 1
    assert sorted(p.name for p in (game / "mods").iterdir()) == ["a.jar", "mine.jar"]
    assert (game / "mods" / "a.jar").read_bytes() == b"new"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(directory):
    handler = lambda *a, **k: Quiet(*a, directory=str(directory), **k)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def test_remote_download_and_hash(tmp_path):
    web = tmp_path / "web"
    web.mkdir()
    (web / "r.jar").write_bytes(b"remote-bytes")
    server = serve(web)
    try:
        url = f"http://127.0.0.1:{server.server_port}/r.jar"
        good = hashlib.sha1(b"remote-bytes").hexdigest()
        pack = core.load_pack(make_pack(tmp_path / "p"))
        pack.remote_mods = [core.RemoteMod("r.jar", url, good)]
        game = tmp_path / "game"
        stats = install.sync_mods(pack, game, lambda f, t: None, Never())
        assert stats["downloaded"] == 1 and (game / "mods" / "r.jar").read_bytes() == b"remote-bytes"
        assert install.sync_mods(pack, game, lambda f, t: None, Never())["downloaded"] == 0
        pack.remote_mods = [core.RemoteMod("bad.jar", url, "0" * 40)]
        with pytest.raises(core.PackError):
            install.sync_mods(pack, tmp_path / "game2", lambda f, t: None, Never())
        assert not list((tmp_path / "game2" / "mods").glob("bad.jar*"))  # 失敗したら途中のファイルを残さない
    finally:
        server.shutdown()


def test_cancel_download(tmp_path):
    web = tmp_path / "web"
    web.mkdir()
    (web / "r.jar").write_bytes(b"x" * 10)
    server = serve(web)

    class Stop:
        def is_set(self):
            return True
    try:
        with pytest.raises(net.Cancelled):
            net.download(f"http://127.0.0.1:{server.server_port}/r.jar", tmp_path / "o.jar", cancel=Stop())
        assert not (tmp_path / "o.jar").exists() and not (tmp_path / "o.jar.part").exists()
    finally:
        server.shutdown()


# ---------------------------------------------------------------- 一連の導入

def test_full_install(tmp_path, monkeypatch):
    launcher = make_launcher(tmp_path / "mc")
    root = make_pack(tmp_path / "p")
    (root / "config").mkdir()
    (root / "config" / "a.toml").write_text("x", encoding="utf-8")
    (root / "icon.png").write_bytes(b"\x89PNG")
    pack = core.load_pack(root)
    monkeypatch.setattr(loaders, "install_loader", lambda *a, **k: "neoforge-21.1.268")
    game = tmp_path / "game"
    seen = []
    result = install.run_install(pack, install.Options(launcher, game, 6144), lambda f, t: seen.append(f), Never())
    assert seen[0] == 0.0 and seen[-1] == 1.0 and seen == sorted(seen)
    assert result.copied == 2 and result.server_added and result.version_id == "neoforge-21.1.268"
    profile = json.loads((launcher / "launcher_profiles.json").read_text(encoding="utf-8"))["profiles"][core.profile_key(pack.id)]
    assert profile["lastVersionId"] == "neoforge-21.1.268" and profile["gameDir"] == str(game) and "-Xmx6144M" in profile["javaArgs"]
    assert profile["icon"].startswith("data:image/png;base64,")
    assert (game / "config" / "a.toml").read_text(encoding="utf-8") == "x" and (game / "options.txt").read_text(encoding="utf-8").startswith("lang:ja_jp")
    assert [s["ip"] for s in nbt.loads((game / "servers.dat").read_bytes())[1]["servers"]] == ["magic.oqiba.com"]
    # 利用者が直した設定は、再導入で上書きしない
    (game / "config" / "a.toml").write_text("mine", encoding="utf-8")
    install.run_install(pack, install.Options(launcher, game, 6144), lambda f, t: None, Never())
    assert (game / "config" / "a.toml").read_text(encoding="utf-8") == "mine"
    assert len(nbt.loads((game / "servers.dat").read_bytes())[1]["servers"]) == 1  # 2回目に増えない


def test_install_rejects_bad_launcher(tmp_path):
    pack = core.load_pack(make_pack(tmp_path / "p"))
    with pytest.raises(core.PackError):
        install.run_install(pack, install.Options(tmp_path / "nolauncher", tmp_path / "g", 4096), lambda f, t: None, Never())


def test_memory_helpers(tmp_path, monkeypatch):
    monkeypatch.setattr(install, "total_ram_mb", lambda: 16384)
    pack = core.load_pack(make_pack(tmp_path / "p", memoryMb=8192))
    assert install.default_memory(pack) == 8192
    monkeypatch.setattr(install, "total_ram_mb", lambda: 4096)
    assert install.default_memory(pack) == 2048 and install.memory_choices() == [2048, 3072]


# ---------------------------------------------------------------- ローダー

def test_fabric_meta(tmp_path, monkeypatch):
    launcher = make_launcher(tmp_path / "mc")
    calls = []

    def fake_bytes(url, timeout=30):
        calls.append(url)
        if url.endswith("/1.21.1"):
            return json.dumps([{"loader": {"version": "0.17.0", "stable": False}}, {"loader": {"version": "0.16.9", "stable": True}}]).encode()
        return json.dumps({"id": "fabric-loader-0.16.9-1.21.1", "inheritsFrom": "1.21.1"}).encode()
    monkeypatch.setattr(net, "fetch_bytes", fake_bytes)
    monkeypatch.setattr(net, "fetch_json", lambda url, timeout=30: json.loads(fake_bytes(url)))
    pack = core.load_pack(make_pack(tmp_path / "p", loader="fabric", loaderVersion=""))
    vid = loaders.install_loader(pack, launcher, lambda f, t: None, Never())
    assert vid == "fabric-loader-0.16.9-1.21.1" and loaders.installed(launcher, vid)
    assert calls[-1].endswith("/1.21.1/0.16.9/profile/json")


@posix
def test_java_detection(tmp_path, monkeypatch):
    launcher = tmp_path / "mc"
    exe = launcher / "runtime" / "java-runtime-delta" / "linux" / "java-runtime-delta" / "bin" / "java"
    exe.parent.mkdir(parents=True)
    exe.write_text('#!/bin/sh\necho \'openjdk version "21.0.3" 2024-04-16\' >&2\n', encoding="utf-8")
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", "/nonexistent")
    monkeypatch.delenv("JAVA_HOME", raising=False)
    assert loaders.find_java(21, launcher) == exe
    assert loaders.find_java(25, launcher) is None
    assert loaders.java_needed("1.21.1") == 21 and loaders.java_needed("1.19.4") == 17 and loaders.java_needed("26.3") == 25


@posix
def test_java8_style_version(tmp_path):
    exe = tmp_path / "java"
    exe.write_text('#!/bin/sh\necho \'java version "1.8.0_391"\' >&2\n', encoding="utf-8")
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    assert loaders.java_major(exe) == 8


@posix
def test_installer_flag_fallback_and_new_version(tmp_path, monkeypatch):
    launcher = make_launcher(tmp_path / "mc")
    fake = tmp_path / "java"
    # 1つ目の綴りは通らず、2つ目で成功して versions にフォルダを作る偽の Java
    fake.write_text(f"""#!/bin/sh
if [ "$3" = "--installClient" ]; then echo "--installClient is not a recognized option"; exit 1; fi
mkdir -p "{launcher}/versions/neoforge-21.1.268" && echo '{{}}' > "{launcher}/versions/neoforge-21.1.268/neoforge-21.1.268.json"
echo done
""", encoding="utf-8")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    web = tmp_path / "web" / "releases" / "net" / "neoforged" / "neoforge" / "21.1.268"
    web.mkdir(parents=True)
    (web / "neoforge-21.1.268-installer.jar").write_bytes(b"jar")
    server = serve(tmp_path / "web")
    base = f"http://127.0.0.1:{server.server_port}/releases"
    monkeypatch.setattr(loaders, "ensure_java", lambda *a, **k: fake)
    orig = loaders.installer_url
    monkeypatch.setattr(loaders, "installer_url", lambda pack: orig(pack).replace("https://maven.neoforged.net/releases", base))
    try:
        pack = core.load_pack(make_pack(tmp_path / "p"))
        logs = []
        vid = loaders.install_loader(pack, launcher, lambda f, t: None, Never(), logs.append)
        assert vid == "neoforge-21.1.268" and any("not a recognized" in l for l in logs)
        # もう入っていれば、導入ツールを動かさない
        monkeypatch.setattr(loaders, "run_installer", lambda *a, **k: (_ for _ in ()).throw(AssertionError("再実行した")))
        assert loaders.install_loader(pack, launcher, lambda f, t: None, Never()) == vid
    finally:
        server.shutdown()


@posix
def test_installer_failure_message(tmp_path, monkeypatch):
    launcher = make_launcher(tmp_path / "mc")
    fake = tmp_path / "java"
    fake.write_text('#!/bin/sh\necho "boom: something broke"; exit 3\n', encoding="utf-8")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    jar = tmp_path / "i.jar"
    jar.write_bytes(b"x")
    with pytest.raises(core.PackError) as e:
        loaders.run_installer(fake, jar, launcher, Never(), lambda t: None)
    assert "boom" in str(e.value)


# ---------------------------------------------------------------- 更新

def test_update_pick():
    release = {"tag_name": "v1.2.0", "assets": [{"name": "ModpackSetup-Setup.exe", "digest": "sha256:abc",
               "browser_download_url": "https://github.com/me/repo/releases/download/v1.2.0/ModpackSetup-Setup.exe"}]}
    assert updater.pick_update(release, "1.1.9", "me/repo")[0] == "v1.2.0"
    assert updater.pick_update(release, "1.2.0", "me/repo") is None
    assert updater.pick_update(release, "1.0.0", "other/repo") is None  # 他人のリポジトリのファイルは使わない
    release["assets"][0]["digest"] = ""
    assert updater.pick_update(release, "1.0.0", "me/repo") is None  # 照合できないファイルは使わない


def test_settings_persist(tmp_path):
    s = core.Settings()
    s["theme"] = "dark"
    s.put_record({"id": "a", "name": "A"})
    s.put_record({"id": "a", "name": "A2"})
    again = core.Settings()
    assert again["theme"] == "dark" and [r["name"] for r in again["installed"]] == ["A2"]
    again.drop_record("a")
    assert core.Settings()["installed"] == []


def test_pack_json_found_in_awkward_places(tmp_path):
    # 2段深い、メモ帳で .txt が付いた、大文字
    root = make_pack(tmp_path / "a" / "b" / "pack")
    (root / "pack.json").rename(root / "Pack.json.txt")
    pack = core.load_pack(tmp_path / "a")
    assert pack.root == root
    # zip の中が2段
    zp = tmp_path / "x.zip"
    with zipfile.ZipFile(zp, "w") as z:
        for f in root.rglob("*"):
            z.write(f, "outer/inner/" + f.relative_to(root).as_posix())
    assert core.load_pack(zp, tmp_path / "t").name


def test_pack_json_missing_but_mods_present(tmp_path):
    (tmp_path / "share" / "mods").mkdir(parents=True)
    (tmp_path / "share" / "mods" / "a.jar").write_bytes(b"x")
    with pytest.raises(core.PackError, match="読み取れませんでした"):
        core.load_pack(tmp_path / "share")


def test_two_packs_is_an_error(tmp_path):
    make_pack(tmp_path / "s" / "one")
    make_pack(tmp_path / "s" / "two")
    with pytest.raises(core.PackError, match="複数"):
        core.load_pack(tmp_path / "s")


def make_prism(root, loader_uid="net.neoforged", loader_ver="21.1.268"):
    root.mkdir(parents=True)
    (root / "instance.cfg").write_text("[General]\nname=魔法使い\nMaxMemAlloc=6144\nOverrideMemory=true\n", encoding="utf-8")
    comps = [{"uid": "net.minecraft", "version": "1.21.1"}]
    if loader_uid:
        comps.append({"uid": loader_uid, "version": loader_ver})
    (root / "mmc-pack.json").write_text(json.dumps({"components": comps, "formatVersion": 1}), encoding="utf-8")
    game = root / "minecraft"
    (game / "mods").mkdir(parents=True)
    (game / "mods" / "a.jar").write_bytes(b"a")
    (game / "mods" / "off.jar.disabled").write_bytes(b"x")
    (game / "config").mkdir()
    (game / "config" / "c.toml").write_text("c", encoding="utf-8")
    (game / "options.txt").write_text("lang:en_us\n", encoding="utf-8")
    return root


def test_prism_export_zip(tmp_path):
    root = make_prism(tmp_path / "src" / "魔法使い")
    zp = tmp_path / "魔法使い.zip"
    with zipfile.ZipFile(zp, "w") as z:
        for f in root.rglob("*"):
            z.write(f, f.relative_to(root).as_posix())
    pack = core.load_pack(zp, tmp_path / "t")
    assert (pack.name, pack.minecraft, pack.loader, pack.loader_version, pack.memory_mb) == ("魔法使い", "1.21.1", "neoforge", "21.1.268", 6144)
    assert [p.name for p in pack.local_mods] == ["a.jar"] and pack.source_kind == "prism"
    assert pack.copy_roots[0].name == "minecraft"


def test_prism_without_loader(tmp_path):
    make_prism(tmp_path / "x", loader_uid=None)
    with pytest.raises(core.PackError, match="ローダー"):
        core.load_pack(tmp_path / "x")


def test_mrpack(tmp_path):
    root = tmp_path / "m"
    (root / "overrides" / "mods").mkdir(parents=True)
    (root / "overrides" / "mods" / "local.jar").write_bytes(b"l")
    index = {"formatVersion": 1, "game": "minecraft", "name": "Fab", "versionId": "2.0",
             "dependencies": {"minecraft": "1.21.1", "fabric-loader": "0.16.9"},
             "files": [{"path": "mods/r.jar", "hashes": {"sha1": "AB"}, "downloads": ["https://cdn.modrinth.com/r.jar"]},
                       {"path": "mods/server.jar", "env": {"client": "unsupported"}, "downloads": ["https://x/s.jar"]},
                       {"path": "resourcepacks/p.zip", "downloads": ["https://x/p.zip"]}]}
    (root / "modrinth.index.json").write_text(json.dumps(index), encoding="utf-8")
    zp = tmp_path / "fab.mrpack"
    with zipfile.ZipFile(zp, "w") as z:
        for f in root.rglob("*"):
            z.write(f, f.relative_to(root).as_posix())
    pack = core.load_pack(zp, tmp_path / "t")
    assert (pack.loader, pack.loader_version, pack.pack_version) == ("fabric", "0.16.9", "2.0")
    assert [m.file for m in pack.remote_mods] == ["r.jar"] and pack.remote_mods[0].sha1 == "ab"
    assert [p.name for p in pack.local_mods] == ["local.jar"]


def test_curseforge_export_explains(tmp_path):
    root = tmp_path / "cf"
    (root / "overrides").mkdir(parents=True)
    (root / "manifest.json").write_text(json.dumps({"manifestType": "minecraftModpack", "files": []}), encoding="utf-8")
    with pytest.raises(core.PackError, match="CurseForge"):
        core.load_pack(root)


def test_prism_install_copies_options(tmp_path, monkeypatch):
    root = make_prism(tmp_path / "p")
    pack = core.load_pack(root)
    launcher = make_launcher(tmp_path / "mc")
    monkeypatch.setattr(install.loaders, "install_loader", lambda *a, **k: "neoforge-21.1.268")
    game = tmp_path / "game"
    install.run_install(pack, install.Options(launcher_dir=launcher, game_dir=game, memory_mb=4096, add_server=False),
                        lambda *a: None, threading.Event())
    assert (game / "mods" / "a.jar").exists() and not (game / "mods" / "off.jar.disabled").exists()
    assert (game / "config" / "c.toml").exists() and (game / "options.txt").read_text(encoding="utf-8").splitlines()[0] == "lang:ja_jp"


def test_java_args_match_launcher_defaults():
    # Minecraft Launcher の既定値と同じ並び（綴りを間違えると Java が起動しない）
    assert core.java_args(4096) == ("-Xmx4096M -XX:+UnlockExperimentalVMOptions -XX:+UseG1GC -XX:G1NewSizePercent=20 "
                                    "-XX:G1ReservePercent=20 -XX:MaxGCPauseMillis=50 -XX:G1HeapRegionSize=32M")


def test_japanese_only_first_time(tmp_path):
    opt = tmp_path / "options.txt"
    opt.write_text("fov:0.5\nlang:en_us\n", encoding="utf-8")
    install.set_japanese(opt)
    assert opt.read_text(encoding="utf-8").splitlines() == ["lang:ja_jp", "fov:0.5"]
    install.set_japanese(tmp_path / "new.txt")
    assert (tmp_path / "new.txt").read_text(encoding="utf-8") == "lang:ja_jp\n"


def test_touch_profile(tmp_path):
    launcher = make_launcher(tmp_path / "mc")
    core.set_profile(launcher, "modpacksetup-x", {"name": "x", "lastUsed": "1970-01-01T00:00:00.000Z"})
    core.touch_profile(launcher, "modpacksetup-x")
    assert core.get_profile(launcher, "modpacksetup-x")["lastUsed"] > "2020"
    with pytest.raises(core.PackError):
        core.touch_profile(launcher, "modpacksetup-missing")


def jar(path, inner):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(inner, "x")


def test_prism_export_without_version_files(tmp_path):
    # Prism で minecraft フォルダだけを書き出した zip（mmc-pack.json が無い）
    src = tmp_path / "src"
    mods = src / "minecraft" / "mods"
    (mods / ".index").mkdir(parents=True)
    jar(mods / "irons_spellbooks-1.21.1-3.16.5.jar", "META-INF/neoforge.mods.toml")
    (mods / ".index" / "a.pw.toml").write_text(
        "filename = 'a.jar'\nx-prismlauncher-loaders = [ 'neoforge' ]\nx-prismlauncher-mc-versions = [ '1.21.1' ]\n", encoding="utf-8")
    zp = tmp_path / "1.21.1 魔法使い.zip"
    with zipfile.ZipFile(zp, "w") as z:
        for f in src.rglob("*"):
            z.write(f, f.relative_to(src).as_posix())
    pack = core.load_pack(zp, tmp_path / "t")
    assert (pack.name, pack.minecraft, pack.loader, pack.loader_version) == ("1.21.1 魔法使い", "1.21.1", "neoforge", "")
    assert pack.loader_label == "NeoForge（最新の安定版）" and [p.name for p in pack.local_mods] == ["irons_spellbooks-1.21.1-3.16.5.jar"]


def test_plain_mods_folder_guessed_from_jars(tmp_path):
    mods = tmp_path / "share" / "mods"
    mods.mkdir(parents=True)
    jar(mods / "sodium-fabric-0.6.0+mc1.21.4.jar", "fabric.mod.json")
    jar(mods / "lithium-fabric-0.14.0+mc1.21.4.jar", "fabric.mod.json")
    pack = core.load_pack(tmp_path / "share")
    assert (pack.name, pack.minecraft, pack.loader) == ("share", "1.21.4", "fabric")


def test_resolve_latest_neoforge(monkeypatch):
    xml = b"<versions><version>21.1.200</version><version>21.1.268</version><version>21.1.300-beta</version><version>21.4.10</version></versions>"
    monkeypatch.setattr(loaders.net, "fetch_bytes", lambda url, timeout=30: xml)
    pack = core.Pack(name="x", id="x", minecraft="1.21.1", loader="neoforge", loader_version="", root=Path("."))
    loaders.resolve_loader_version(pack)
    assert pack.loader_version == "21.1.268"
    assert loaders.neoforge_prefix("26.1") == "26.1." and loaders.neoforge_prefix("1.21") == "21.0."


def test_read_tail_and_problems(tmp_path):
    log = tmp_path / "latest.log"
    log.write_bytes(("[INFO] ok\n" * 50 + "[ERROR] boom\njava.lang.RuntimeException: x\n\tat a.b(C.java:1)\n[INFO] fine\n").encode("utf-8"))
    text = core.read_tail(log)
    assert text.endswith("[INFO] fine\n")
    assert core.problems_only(text).splitlines() == ["[ERROR] boom", "java.lang.RuntimeException: x", "\tat a.b(C.java:1)"]
    short = core.read_tail(log, limit=40)
    assert short.startswith("（長いので") and "boom" not in short.splitlines()[0]
    (tmp_path / "sjis.txt").write_bytes("エラー\n".encode("cp932"))
    assert core.read_tail(tmp_path / "sjis.txt") == "エラー\n"
    assert core.read_tail(tmp_path / "none.txt") is None


def test_log_sources_pick_newest_crash(tmp_path):
    game = tmp_path / "g"
    (game / "crash-reports").mkdir(parents=True)
    old, new = game / "crash-reports" / "a.txt", game / "crash-reports" / "b.txt"
    old.write_text("a", encoding="utf-8"); new.write_text("b", encoding="utf-8")
    os.utime(old, (1, 1))
    src = {k: p for k, _, p, _ in core.log_sources(tmp_path / "mc", game)}
    assert src["crash"] == new and src["game"] == game / "logs" / "latest.log"
    assert src["launcher"] == tmp_path / "mc" / "launcher_log.txt"


def test_launcher_problems_are_focused():
    log = ("[Warning: x: TelemetryEventSink_1DS.cpp(1)] noise\n"
           "[Error: x: localization.cpp(110)] No translation found\n"
           "[Info: x: MinecraftJavaLoggingContext.cpp(68)] Launcher/launcher (main) Info Unrecognized VM option 'G1ReservedPercent=20'\n"
           "[Info: x: MinecraftJavaLoggingContext.cpp(68)] Launcher/monitor (Process Monitor) Fatal Process crashed with exit code 1\n")
    lines = core.problems_only(log, launcher=True).splitlines()
    assert len(lines) == 2 and "Unrecognized" in lines[0] and "exit code 1" in lines[1]
