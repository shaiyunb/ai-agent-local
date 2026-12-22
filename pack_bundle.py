"""开发用：把运行时与模型附加到 PyInstaller exe 尾部，生成单文件交付版。"""
import os
import struct
import sys
import zipfile

MAGIC = b"MEI\x0c\x0b\x0a\x0b\x0e"
COOKIE_SIZE = 88


def main():
    exe, runtime, model_dir, out = sys.argv[1:5]
    data = open(exe, "rb").read()
    pos = data.rfind(MAGIC)
    if pos < 0:
        raise SystemExit("未找到 PyInstaller 标记")
    cookie = bytearray(data[pos:pos + COOKIE_SIZE])
    pkg_len = struct.unpack("!I", cookie[8:12])[0]

    zip_path = out + ".payload.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_STORED, allowZip64=True) as zf:
        for root, _, files in os.walk(runtime):
            for name in files:
                path = os.path.join(root, name)
                arc = "runtime/" + os.path.relpath(path, runtime).replace("\\", "/")
                zf.write(path, arc)
        for name in os.listdir(model_dir):
            path = os.path.join(model_dir, name)
            if os.path.isfile(path):
                zf.write(path, "models/" + name)

    zip_len = os.path.getsize(zip_path)
    struct.pack_into("!I", cookie, 8, pkg_len + zip_len + COOKIE_SIZE)
    with open(out, "wb") as dst:
        dst.write(data)
        with open(zip_path, "rb") as src:
            while True:
                chunk = src.read(4 * 1024 * 1024)
                if not chunk:
                    break
                dst.write(chunk)
        dst.write(cookie)
    print("已生成", out, round(os.path.getsize(out) / 1024 / 1024 / 1024, 2), "GB")
    print("运行时", round(sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(runtime) for f in fs) / 1024 / 1024, 1), "MB")
    print("载荷", round(zip_len / 1024 / 1024 / 1024, 2), "GB")


if __name__ == "__main__":
    main()
