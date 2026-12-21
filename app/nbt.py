"""Minecraft の servers.dat（圧縮なしの NBT）を読み書きする最小の実装"""
import struct


class Byte(int): pass
class Short(int): pass
class Int(int): pass
class Long(int): pass
class Float(float): pass
class Double(float): pass
class ByteArray(bytes): pass
class IntArray(list): pass
class LongArray(list): pass


class NBTList(list):
    def __init__(self, tag_id=0, items=()):
        super().__init__(items)
        self.tag_id = tag_id


MAX_DEPTH = 64


def _mutf8_decode(raw):
    i, units = 0, []
    while i < len(raw):
        b = raw[i]
        if b < 0x80:
            units.append(b); i += 1
        elif b >> 5 == 0b110:
            units.append(((b & 0x1F) << 6) | (raw[i + 1] & 0x3F)); i += 2
        elif b >> 4 == 0b1110:
            units.append(((b & 0x0F) << 12) | ((raw[i + 1] & 0x3F) << 6) | (raw[i + 2] & 0x3F)); i += 3
        else:
            raise ValueError("NBTの文字列が壊れている")
    return struct.pack(f">{len(units)}H", *units).decode("utf-16-be", "surrogatepass") if units else ""


def _mutf8_encode(text):
    units = struct.unpack(f">{len(text.encode('utf-16-be', 'surrogatepass')) // 2}H",
                          text.encode("utf-16-be", "surrogatepass")) if text else ()
    out = bytearray()
    for u in units:
        if u == 0:
            out += b"\xc0\x80"
        elif u < 0x80:
            out.append(u)
        elif u < 0x800:
            out += bytes((0xC0 | (u >> 6), 0x80 | (u & 0x3F)))
        else:
            out += bytes((0xE0 | (u >> 12), 0x80 | ((u >> 6) & 0x3F), 0x80 | (u & 0x3F)))
    return bytes(out)


class _Reader:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def take(self, n):
        if n < 0 or self.pos + n > len(self.data):
            raise ValueError("NBTが途中で終わっている")
        chunk = self.data[self.pos:self.pos + n]
        self.pos += n
        return chunk

    def num(self, fmt):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))[0]

    def string(self):
        return _mutf8_decode(self.take(self.num(">H")))

    def payload(self, tag, depth):
        if depth > MAX_DEPTH:
            raise ValueError("NBTの入れ子が深すぎる")
        if tag == 1: return Byte(self.num(">b"))
        if tag == 2: return Short(self.num(">h"))
        if tag == 3: return Int(self.num(">i"))
        if tag == 4: return Long(self.num(">q"))
        if tag == 5: return Float(self.num(">f"))
        if tag == 6: return Double(self.num(">d"))
        if tag == 7: return ByteArray(self.take(self.num(">i")))
        if tag == 8: return self.string()
        if tag == 9:
            inner, count = self.num(">b"), self.num(">i")
            return NBTList(inner, [self.payload(inner, depth + 1) for _ in range(max(count, 0))])
        if tag == 10:
            result = {}
            while True:
                inner = self.num(">b")
                if inner == 0:
                    return result
                key = self.string()
                result[key] = self.payload(inner, depth + 1)
        if tag == 11: return IntArray(self.num(">i") for _ in range(self.num(">i")))
        if tag == 12: return LongArray(self.num(">q") for _ in range(self.num(">i")))
        raise ValueError(f"知らないNBTの種類: {tag}")


def loads(data):
    """(ルートの名前, ルートの中身) を返す"""
    reader = _Reader(data)
    tag = reader.num(">b")
    if tag != 10:
        raise ValueError("NBTの先頭が複合タグではない")
    return reader.string(), reader.payload(10, 0)


def _tag_of(value):
    for cls, tag in ((Byte, 1), (Short, 2), (Int, 3), (Long, 4), (Float, 5), (Double, 6), (ByteArray, 7),
                     (NBTList, 9), (IntArray, 11), (LongArray, 12)):
        if isinstance(value, cls):
            return tag
    if isinstance(value, bool): return 1
    if isinstance(value, int): return 3
    if isinstance(value, float): return 6
    if isinstance(value, str): return 8
    if isinstance(value, dict): return 10
    raise TypeError(f"NBTにできない型: {type(value)}")


def _write_string(out, text):
    raw = _mutf8_encode(text)
    out += struct.pack(">H", len(raw)) + raw


def _write_payload(out, value):
    tag = _tag_of(value)
    if tag == 1: out += struct.pack(">b", int(value))
    elif tag == 2: out += struct.pack(">h", value)
    elif tag == 3: out += struct.pack(">i", value)
    elif tag == 4: out += struct.pack(">q", value)
    elif tag == 5: out += struct.pack(">f", value)
    elif tag == 6: out += struct.pack(">d", value)
    elif tag == 7: out += struct.pack(">i", len(value)) + bytes(value)
    elif tag == 8: _write_string(out, value)
    elif tag == 9:
        out += struct.pack(">bi", value.tag_id, len(value))
        for item in value:
            _write_payload(out, item)
    elif tag == 10:
        for key, item in value.items():
            out += struct.pack(">b", _tag_of(item))
            _write_string(out, key)
            _write_payload(out, item)
        out += b"\x00"
    elif tag == 11:
        out += struct.pack(">i", len(value)) + b"".join(struct.pack(">i", v) for v in value)
    elif tag == 12:
        out += struct.pack(">i", len(value)) + b"".join(struct.pack(">q", v) for v in value)


def dumps(name, root):
    out = bytearray(b"\x0a")
    _write_string(out, name)
    _write_payload(out, root)
    return bytes(out)


def add_server(path, name, address):
    """servers.dat に参加先を足す。同じアドレスがすでにあれば何もしない（足したら True）"""
    import os
    try:
        with open(path, "rb") as f:
            root_name, root = loads(f.read())
    except FileNotFoundError:
        root_name, root = "", {}
    servers = root.get("servers")
    if not isinstance(servers, NBTList) or (servers.tag_id not in (0, 10) and len(servers)):
        servers = NBTList(10, [])
    elif servers.tag_id == 0:
        servers.tag_id = 10
    if any(isinstance(s, dict) and str(s.get("ip", "")).lower() == address.lower() for s in servers):
        return False
    servers.append({"name": name, "ip": address})
    root["servers"] = servers
    tmp = str(path) + ".tmp"
    with open(tmp, "wb") as f:
        f.write(dumps(root_name, root))
    os.replace(tmp, path)
    return True
