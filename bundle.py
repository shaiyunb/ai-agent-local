"""首次运行时，把附加在 exe 尾部的运行时和模型释放到用户目录。"""
import json
import os
import struct
import sys
import zipfile

HOME = os.path.join(os.environ.get("USERPROFILE") or os.path.expanduser("~"), ".ai_agent")
MANIFEST = os.path.join(HOME, "bundle_manifest.json")
VERSION = "local-bundle-1"          # 改动内置文件时递增，触发重新释放
EOCD_SIG = b"PK\x05\x06"
COOKIE_MAGIC = b"MEI\x0c\x0b\x0a\x0b\x0e"


class _OffsetFile:
    """把文件中的一段区域包装成 ZipFile 可读的流。"""

    def __init__(self, fp, start, end):
        self.fp, self.start, self.end = fp, start, end
        self.pos = 0

    def seek(self, offset, whence=0):
        if whence == 0:
            self.pos = offset
        elif whence == 1:
            self.pos += offset
        else:
            self.pos = self.end - self.start + offset
        self.fp.seek(self.start + self.pos)
        return self.pos

    def tell(self):
        return self.pos

    def read(self, size=-1):
        remain = self.end - self.start - self.pos
        if size is None or size < 0 or size > remain:
            size = remain
        data = self.fp.read(size)
        self.pos += len(data)
        return data

    def seekable(self):
        return True


def _find_payload(path):
    """定位追加在 exe 尾部的 ZIP 区域（起止偏移）。"""
    size = os.path.getsize(path)
    with open(path, "rb") as fp:
        tail_start = max(0, size - 65557)
        fp.seek(tail_start)
        tail = fp.read()
    idx = tail.rfind(EOCD_SIG)
    if idx < 0 or len(tail) < idx + 22:
        return None
    _, _, _, _, _, cd_size, cd_off, comment_len = struct.unpack(
        "<4s4H2LH", tail[idx:idx + 22]
    )
    eocd_pos = tail_start + idx
    start = eocd_pos - cd_size - cd_off
    end = eocd_pos + 22 + comment_len
    if start < 0 or end > size:
        return None
    return start, end


def _need_extract():
    required = [
        os.path.join(HOME, "runtime", "llama-server.exe"),
        os.path.join(HOME, "models", "qwen2.5-1.5b-q4_k_m.gguf"),
    ]
    if os.path.exists(MANIFEST):
        try:
            with open(MANIFEST, "r", encoding="utf-8") as fp:
                if json.load(fp).get("version") == VERSION:
                    if all(os.path.exists(p) and os.path.getsize(p) > 0 for p in required):
                        return False
        except Exception:
            pass
    return True


def _log(msg):
    """调试日志：定位首次释放的卡点。"""
    if not os.environ.get("AIAGENT_DEBUG"):
        return
    try:
        path = os.path.join(os.environ.get("TEMP") or ".", "ai_agent_debug.log")
        with open(path, "a", encoding="utf-8") as fp:
            fp.write(msg + "\n")
    except Exception:
        pass


def ensure(progress=None):
    """若内置文件尚未释放，则解压；返回是否执行了释放。"""
    _log("ensure start, frozen=%s exe=%s" % (getattr(sys, "frozen", False), sys.executable))
    if not getattr(sys, "frozen", False):
        _log("not frozen -> skip")
        return False
    if not _need_extract():
        _log("no need extract -> skip")
        return False
    _log("need extract")
    region = _find_payload(sys.executable)
    _log("payload region: %s" % (region,))
    if not region:
        return False
    os.makedirs(HOME, exist_ok=True)
    _log("open exe")
    with open(sys.executable, "rb") as fp:
        _log("open zip")
        zf = zipfile.ZipFile(_OffsetFile(fp, region[0], region[1]))
        _log("zip opened, entries=%d" % len(zf.infolist()))
        for info in zf.infolist():
            if info.is_dir():
                continue
            _log("extract " + info.filename)
            if progress:
                progress(info.filename)
            zf.extract(info, HOME)
        zf.close()
    _log("write manifest")
    with open(MANIFEST, "w", encoding="utf-8") as fp:
        json.dump({"version": VERSION}, fp)
    _log("done")
    return True
