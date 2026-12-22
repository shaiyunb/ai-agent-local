"""分段并行下载大文件（开发用）。"""
import os
import sys
import threading
import time

import requests

URL = "https://hf-mirror.com/bartowski/Qwen_Qwen3-1.7B-GGUF/resolve/main/Qwen_Qwen3-1.7B-Q4_K_M.gguf"
PATH = r"D:\Qwen1.7B\models\Qwen3-1.7B-Q4_K_M.gguf"
N = 8


def main():
    head = requests.head(URL, allow_redirects=True, timeout=30)
    total = int(head.headers["Content-Length"])
    print("总大小", round(total / 1024 / 1024, 1), "MB", flush=True)
    with open(PATH, "wb") as fp:
        fp.truncate(total)
    step = total // N
    done = [0] * N
    errors = [None] * N

    def worker(i):
        start = i * step
        end = total - 1 if i == N - 1 else (i + 1) * step - 1
        for attempt in range(6):
            try:
                r = requests.get(URL, headers={"Range": "bytes=%d-%d" % (start, end)}, stream=True, timeout=120)
                if r.status_code != 206:
                    raise RuntimeError("状态码 %s" % r.status_code)
                with open(PATH, "r+b") as fp:
                    fp.seek(start)
                    for buf in r.iter_content(1024 * 1024):
                        if buf:
                            fp.write(buf)
                            done[i] += len(buf)
                r.close()
                return
            except Exception as exc:
                errors[i] = "%s: %s" % (type(exc).__name__, exc)
                done[i] = 0
                time.sleep(2)
        errors[i] = errors[i] or "重试耗尽"

    threads = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(N)]
    for t in threads:
        t.start()
    while any(t.is_alive() for t in threads):
        time.sleep(5)
        got = sum(done)
        print("已下载", round(got / 1024 / 1024, 1), "MB", round(got / total * 100, 1), "%", flush=True)
    for t in threads:
        t.join()
    bad = [e for e in errors if e]
    if bad:
        print("部分分段失败:", bad, flush=True)
        sys.exit(1)
    size = os.path.getsize(PATH)
    print("完成，文件大小", size, "预期", total, flush=True)
    if size != total:
        sys.exit(1)


if __name__ == "__main__":
    main()
