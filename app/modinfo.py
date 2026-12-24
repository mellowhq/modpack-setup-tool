"""MOD の jar から、名前・バージョン・説明・アイコンを読み取る。
一度読んだものは data_dir()/cache に置き、次からはそれを使う"""
import hashlib
import json
import posixpath
import re
import threading
import tomllib
import zipfile
from io import BytesIO
from pathlib import Path

from PySide6.QtCore import QByteArray, QRect, Qt
from PySide6.QtGui import QImage, QPainter

import core

ICON = 128
FORMAT = 4  # 読み取り方を変えたら増やす（古いキャッシュを使わないように）
META = ("META-INF/neoforge.mods.toml", "META-INF/mods.toml", "quilt.mod.json", "fabric.mod.json")
_lock = threading.Lock()
_cache = {"loaded": False, "data": {}, "dirty": False}


def cache_dir():
    path = core.data_dir() / "cache"
    (path / "icons").mkdir(parents=True, exist_ok=True)
    return path


def _entries():
    if not _cache["loaded"]:
        data = core.read_json(cache_dir() / "mods.json", {})
        _cache["data"] = data.get("mods", {}) if isinstance(data, dict) and data.get("format") == FORMAT else {}
        _cache["loaded"] = True
    return _cache["data"]


def save_cache():
    with _lock:
        if _cache["dirty"]:
            core.write_json(cache_dir() / "mods.json", {"format": FORMAT, "mods": _cache["data"]})
            _cache["dirty"] = False


def forget_cache():
    with _lock:
        _cache.update(loaded=False, data={}, dirty=False)


# ---------------------------------------------------------------- 文字の情報

def pretty_name(file_name):
    """ファイル名から、バージョンなどを除いた名前を作る"""
    stem = re.sub(r"\.jar(\.disabled)?$", "", file_name, flags=re.I)
    stem = re.sub(r"^\[[^\]]*\]\s*", "", stem)
    stem = re.split(r"[-_+ ]v?(?=\d)|[-_ ](?=(?:mc|neoforge|forge|fabric|quilt)\b)", stem, maxsplit=1, flags=re.I)[0]
    return re.sub(r"[_\-]+", " ", stem).strip() or file_name


def _version_in(file_name):
    found = re.findall(r"\d+(?:\.\d+)+(?:[-+.][\w.]+)*", re.sub(r"\.jar$", "", file_name, flags=re.I))
    return found[-1][:40] if found else ""


def _first(value):
    if isinstance(value, list):
        return value[0] if value and isinstance(value[0], dict) else {}
    return value if isinstance(value, dict) else {}


def _loose_toml(text):
    """書き方が少し崩れている mods.toml から、必要な項目だけを拾う"""
    out = {}
    for key in ("modId", "displayName", "version", "logoFile", "description"):
        m = re.search(key + r"\s*=\s*(?:'''(.*?)'''|\"\"\"(.*?)\"\"\"|\"((?:[^\"\\]|\\.)*)\"|'([^']*)')", text, re.S)
        if m:
            out[key] = next((g for g in m.groups() if g is not None), "")
    return out


def _read_meta(archive, names):
    for entry in META:
        if entry not in names or archive.getinfo(entry).file_size > 512 * 1024:
            continue
        text = archive.read(entry).decode("utf-8-sig", "replace")
        if entry.endswith(".toml"):
            try:
                raw = tomllib.loads(text)
                mod = {"logoFile": raw.get("logoFile"), **_first(raw.get("mods"))}
            except (tomllib.TOMLDecodeError, ValueError):
                mod = _loose_toml(text)
            if mod.get("modId") or mod.get("displayName"):
                return {"id": mod.get("modId"), "name": mod.get("displayName"), "version": mod.get("version"),
                        "text": mod.get("description"), "icon": mod.get("logoFile")}
            continue
        try:
            raw = json.loads(text, strict=False)
        except ValueError:
            continue
        if not isinstance(raw, dict):
            continue
        if entry == "quilt.mod.json":
            loader = raw.get("quilt_loader") if isinstance(raw.get("quilt_loader"), dict) else {}
            info = loader.get("metadata") if isinstance(loader.get("metadata"), dict) else {}
            raw = {"id": loader.get("id"), "version": loader.get("version"), "name": info.get("name"),
                   "description": info.get("description"), "icon": info.get("icon")}
        icon = raw.get("icon")
        if isinstance(icon, dict):
            sizes = sorted(icon.items(), key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else 0)
            icon = sizes[-1][1] if sizes else None
        return {"id": raw.get("id"), "name": raw.get("name"), "version": raw.get("version"),
                "text": raw.get("description"), "icon": icon}
    return {}


def _inner_jar(archive, names, file_name):
    """中に本体の jar を抱えているだけの MOD（Connector など）は、その本体を読む"""
    token = re.split(r"[-_+. ]", file_name.lower())[0]
    inner = [n for n in names if n.startswith("META-INF/jarjar/") and n.endswith(".jar") and token and token in n.lower()]
    for name in sorted(inner, key=lambda n: archive.getinfo(n).file_size, reverse=True)[:1]:
        if archive.getinfo(name).file_size < 40 * 1024 * 1024:
            return BytesIO(archive.read(name))
    return None


# ---------------------------------------------------------------- 絵

def _image(archive, name):
    info = archive.getinfo(name)
    if info.file_size > 6 * 1024 * 1024:
        return None
    img = QImage.fromData(QByteArray(archive.read(name)))
    return None if img.isNull() else img.convertToFormat(QImage.Format.Format_ARGB32)


def _colour_score(img):
    small = img.scaled(16, 16, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
    solid, vivid, tones = 0, 0, set()
    for y in range(16):
        for x in range(16):
            c = small.pixelColor(x, y)
            if c.alpha() > 128:
                solid += 1
                vivid += c.hsvSaturation() > 60 and c.value() > 60
                tones.add((c.red() // 40, c.green() // 40, c.blue() // 40))
    return solid / 256, vivid / 256, len(tones)


def _item_art(archive, names, mod_id, title):
    """アイコンの無い MOD は、その MOD が追加するアイテムの絵を代わりに使う"""
    pattern = re.compile(r"assets/([^/]+)/textures/items?/(?:[^/]+/)*([^/]+)\.png$")
    words = {w for w in re.split(r"[^a-z0-9]+", f"{mod_id} {title}".lower()) if len(w) > 3}
    words |= {w[:-1] for w in words if w.endswith("s")}
    ranked = []
    for name in names:
        m = pattern.match(name)
        if not m or (mod_id and m.group(1) != mod_id) or re.search(r"empty|blank|template|overlay|slot|layer|_0\d|placeholder", m.group(2)):
            continue
        ranked.append((-sum(w in m.group(2) for w in words), len(m.group(2)), name))
    best, best_score = None, -1.0
    for hits, _, name in sorted(ranked)[:40]:
        img = _image(archive, name)
        if img is None or img.width() != img.height() or img.width() > 64:
            continue
        solid, vivid, tones = _colour_score(img)
        score = -hits * 0.6 + min(solid, 0.7) + vivid * 0.8 + min(tones, 12) * 0.05
        if score > best_score:
            best, best_score = img, score
    return best


def _pick_icon(archive, names, meta, title):
    lower = {n.lower(): n for n in names}
    wide = None
    wanted = str(meta.get("icon") or "").replace("\\", "/").strip("/")
    options = []
    if wanted:
        options.append(posixpath.normpath(wanted).replace("../", ""))
    options += [f"{meta.get('id')}-icon.png", "icon.png", "logo.png", "pack.png"]
    options += sorted((n for n in names if re.fullmatch(r"(?:assets/[^/]+/)?[^/]*(?:icon|logo)[^/]*\.png", n, re.I)), key=len)
    for option in options:
        name = lower.get(option.lower())
        if not name:
            continue
        img = _image(archive, name)
        if img is None:
            continue
        ratio = img.width() / max(1, img.height())
        if 0.6 <= ratio <= 1.6:
            return img
        wide = wide or img
    return _item_art(archive, names, str(meta.get("id") or ""), title) or wide


def square(img, size=ICON):
    """正方形の透明な台紙に収める。ドット絵は、にじませずに拡大する"""
    pixel = max(img.width(), img.height()) <= 64
    mode = Qt.TransformationMode.FastTransformation if pixel else Qt.TransformationMode.SmoothTransformation
    fitted = img.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, mode)
    out = QImage(size, size, QImage.Format.Format_ARGB32)
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.drawImage(QRect((size - fitted.width()) // 2, (size - fitted.height()) // 2, fitted.width(), fitted.height()), fitted)
    p.end()
    return out


def tint_of(img):
    """絵の中で一番目立つ色（色相 0〜1、鮮やかさ 0〜1、量）。灰色ばかりなら None"""
    small = img.scaled(24, 24, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    bins = {}
    for y in range(24):
        for x in range(24):
            c = small.pixelColor(x, y)
            s, v = c.hsvSaturationF(), c.valueF()
            if c.alpha() < 128 or s < 0.22 or v < 0.18:
                continue
            slot = bins.setdefault(int(c.hsvHueF() * 18) % 18, [0.0, 0.0, 0.0])
            weight = s * v
            slot[0] += weight
            slot[1] += c.hsvHueF() * weight
            slot[2] += s * weight
    if not bins:
        return None
    weight, hue, sat = max(bins.values())
    return [round(hue / weight, 4), round(sat / weight, 4), round(weight, 2)] if weight > 6 else None


def blend_tint(tints):
    """MOD たちの色を多数決でまとめて、起動構成の色を決める"""
    bins = {}
    for tint in filter(None, tints):
        slot = bins.setdefault(int(tint[0] * 12) % 12, [0.0, 0.0, 0.0])
        slot[0] += tint[2]
        slot[1] += tint[0] * tint[2]
        slot[2] += tint[1] * tint[2]
    if not bins:
        return None
    weight, hue, sat = max(bins.values())
    return [round(hue / weight, 4), round(sat / weight, 4), round(weight, 2)]


# ---------------------------------------------------------------- 入口

def letter_of(name):
    m = re.search(r"\w", name or "")
    return m.group(0).upper() if m else "?"


def blank(file_name):
    name = pretty_name(file_name)
    return {"file": file_name, "name": name, "version": _version_in(file_name), "text": "", "icon": "",
            "letter": letter_of(name), "tint": None}


def _parse(path):
    info = blank(path.name)
    with zipfile.ZipFile(path) as outer:
        names = outer.namelist()
        meta, source, opened = _read_meta(outer, set(names)), outer, None
        try:
            if not meta:
                inner = _inner_jar(outer, names, path.name)
                if inner:
                    opened = zipfile.ZipFile(inner)
                    found = _read_meta(opened, set(opened.namelist()))
                    if found:
                        meta, source = found, opened
            title = str(meta.get("name") or "").strip()
            if title and "${" not in title:
                info["name"] = title[:80]
                info["letter"] = letter_of(title)
            version = str(meta.get("version") or "")
            if version and "${" not in version:
                info["version"] = version[:40]
            info["text"] = re.sub(r"\s+", " ", str(meta.get("text") or "")).strip()[:240]
            img = _pick_icon(source, source.namelist(), meta, info["name"])
            if img is None and source is not outer:
                img = _pick_icon(outer, names, meta, info["name"])
        finally:
            if opened:
                opened.close()
    if img is not None:
        img = square(img)
        name = hashlib.sha1(f"{path.name}|{path.stat().st_size}|{FORMAT}".encode()).hexdigest()[:20] + ".png"
        if img.save(str(cache_dir() / "icons" / name), "PNG"):
            info["icon"] = name
            info["tint"] = tint_of(img)
    return info


def read(path):
    """1つの jar の情報。読めない jar でも、ファイル名から分かることは返す"""
    path = Path(path)
    try:
        key = f"{path.name}|{path.stat().st_size}"
    except OSError:
        return blank(path.name)
    with _lock:
        hit = _entries().get(key)
    if hit and (not hit["icon"] or (cache_dir() / "icons" / hit["icon"]).is_file()):
        return dict(hit)
    try:
        info = _parse(path)
    except Exception:  # 壊れた jar や変わった作りの jar でも、導入そのものは止めない
        info = blank(path.name)
    with _lock:
        _entries()[key] = info
        _cache["dirty"] = True
    return dict(info)


def read_all(paths):
    infos = [read(p) for p in paths]
    save_cache()
    return infos


def icon_url(info):
    from PySide6.QtCore import QUrl
    return QUrl.fromLocalFile(str(cache_dir() / "icons" / info["icon"])).toString() if info.get("icon") else ""


def arrange(infos):
    """絵のある MOD を前に、似た色が固まらないように並べる"""
    with_art = [i for i in infos if i["icon"]]
    without = [i for i in infos if not i["icon"]]
    with_art.sort(key=lambda i: hashlib.sha1(i["name"].encode()).hexdigest())
    return with_art + sorted(without, key=lambda i: i["name"].lower())
