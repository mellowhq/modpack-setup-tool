"""ダウンロードまわり"""
import hashlib
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

UA = "ModpackSetup"


class Cancelled(Exception):
    pass


def _open(url, timeout):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout)


def fetch_bytes(url, timeout=30):
    with _open(url, timeout) as response:
        return response.read()


def fetch_json(url, timeout=30):
    return json.loads(fetch_bytes(url, timeout))


def download(url, dest, sha1="", sha512="", progress=None, cancel=None, timeout=60):
    """dest にダウンロードする。途中のファイルは .part に置き、照合が通ってから本来の名前にする。
    progress には 0〜1 を渡す（大きさが分からないときは呼ばない）"""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    h1, h512 = hashlib.sha1(), hashlib.sha512()
    done = 0
    try:
        with _open(url, timeout) as response, open(part, "wb") as out:
            total = int(response.headers.get("Content-Length") or 0)
            while chunk := response.read(256 * 1024):
                if cancel is not None and cancel.is_set():
                    raise Cancelled()
                out.write(chunk)
                h1.update(chunk)
                h512.update(chunk)
                done += len(chunk)
                if progress and total:
                    progress(min(1.0, done / total))
        if sha1 and h1.hexdigest() != sha1.lower():
            raise ValueError(f"ダウンロードしたファイルの中身が一致しません（{dest.name}）")
        if sha512 and h512.hexdigest() != sha512.lower():
            raise ValueError(f"ダウンロードしたファイルの中身が一致しません（{dest.name}）")
        os.replace(part, dest)
    except BaseException:
        try:
            part.unlink()
        except OSError:
            pass
        raise
    return dest


def explain(error):
    """通信まわりの例外を、利用者向けの文にする"""
    if isinstance(error, urllib.error.HTTPError):
        return f"ダウンロード先がエラーを返しました（{error.code}）。"
    if isinstance(error, (urllib.error.URLError, TimeoutError, OSError)):
        return "ネットにつながりませんでした。接続を確認して、もう一度お試しください。"
    return str(error)
