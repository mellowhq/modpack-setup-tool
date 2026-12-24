"""画面とエラー文の言語。文章は lang/<コード>.json に置く"""
import json
import sys
from pathlib import Path

LANGUAGES = [("ja", "日本語"), ("en", "English"), ("ko", "한국어"), ("zh-Hans", "简体中文"), ("zh-Hant", "繁體中文")]
CODES = [code for code, _ in LANGUAGES]
GAME_CODES = {"ja": "ja_jp", "en": "en_us", "ko": "ko_kr", "zh-Hans": "zh_cn", "zh-Hant": "zh_tw"}

_cache = {}
_state = {"code": "ja"}


def base_dir():
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def load(code):
    if code not in _cache:
        _cache[code] = json.loads((base_dir() / "lang" / f"{code}.json").read_text(encoding="utf-8"))
    return _cache[code]


def match(tag):
    """「zh-Hant-TW」「en-US」のような表記から、対応している言語を選ぶ。無ければ英語"""
    tag = (tag or "").replace("_", "-")
    low = tag.lower()
    if low.startswith("zh"):
        return "zh-Hant" if any(x in low for x in ("hant", "-tw", "-hk", "-mo")) else "zh-Hans"
    return next((c for c in CODES if low.split("-")[0] == c), "en")


def set_language(code):
    _state["code"] = code if code in CODES else "en"
    return _state["code"]


def current():
    return _state["code"]


def strings():
    """今の言語の文章。訳が抜けている項目は英語で埋める"""
    return {**load("en"), **load(_state["code"])}


def t(key, **values):
    table = load(_state["code"])
    if values.get("n") == 1 and key + "_one" in table:
        key += "_one"
    text = table.get(key) or load("en").get(key) or key
    for name, value in values.items():
        text = text.replace("{" + name + "}", str(value))
    return text
