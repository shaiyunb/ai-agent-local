"""工具：联网搜索 + 本地终端（执行前回调确认，高危命令直接拒绝）。"""
import re
import subprocess
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

import config

# 高危命令特征：命中即拒绝，连确认都不问（保守策略，宁可误拦）
DANGER_PATTERNS = [
    r"(^|[;&|]\s*)(format|mkfs|diskpart|shutdown)\b",
    r"\bdd\s+if=",
    r"\brm\s+-[a-zA-Z]*[rR]",
    r"\brmdir\s+/s\b", r"\bdel\s+/[sS]\b",
    r"\bdel\s+/[qQ]\b[^\n]*\*",
    r"Remove-Item[^\n]*-Recurse",
    r"\bgit\s+clean\s+-[a-zA-Z]*[fdx]",
    r"\breg\s+delete\b",
    r"(curl|wget)[^\n]*\|\s*(ba)?sh",
    r":\(\)\s*\{", r">\s*/dev/sd",
]


def is_dangerous(command: str) -> bool:
    return any(re.search(p, command, re.I) for p in DANGER_PATTERNS)


def _decode(data: bytes) -> str:
    """终端输出在 Windows 上可能是 GBK，逐个编码尝试。"""
    for enc in ("utf-8", "gbk"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


class Terminal:
    def __init__(self, work_dir: Path, timeout: int = 60, confirm=None):
        self.work_dir = Path(work_dir)
        self.timeout = timeout
        self.confirm = confirm          # 由界面提供的确认回调，返回 True/False/"always"
        self.auto_ok = False            # 用户选择“始终允许”后不再逐条确认

    def run(self, command: str) -> str:
        command = (command or "").strip()
        if not command:
            return "错误：命令为空"
        if is_dangerous(command):
            return "已拒绝：该命令属于高危操作（格式化/批量删除/系统破坏），不予执行。"

        if not self.auto_ok:
            answer = self.confirm(command) if self.confirm else True
            if answer == "always":
                self.auto_ok = True
            elif answer is not True:
                return "用户拒绝执行该命令。"

        if not self.work_dir.is_dir():
            return f"错误：工作目录不存在：{self.work_dir}"
        try:
            p = subprocess.run(
                command, shell=True, cwd=str(self.work_dir),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                timeout=self.timeout,
            )
        except subprocess.TimeoutExpired:
            return f"错误：命令超时（{self.timeout} 秒）"
        except Exception as e:
            return f"错误：{e}"

        out, err = _decode(p.stdout), _decode(p.stderr)
        result = f"退出码：{p.returncode}\n标准输出：\n{out or '（空）'}"
        if err.strip():
            result += f"\n错误输出：\n{err}"
        return result


def ensure_local_server(settings: dict, emit) -> None:
    """确保本机模型服务可用；没启动就自动拉起，并等待加载完成。"""
    port = int(settings.get("local_port") or 8080)
    url = f"http://127.0.0.1:{port}/v1/models"

    def alive():
        try:
            return requests.get(url, timeout=2).status_code == 200
        except Exception:
            return False

    if alive():
        return

    server = Path(settings.get("local_runtime") or config.HOME / "runtime" / "llama-server.exe")
    model = Path(settings.get("local_model") or config.HOME / "models" / "qwen2.5-1.5b-q4_k_m.gguf")
    if not server.is_file():
        raise RuntimeError(f"找不到本地模型服务：{server}")
    if not model.is_file():
        raise RuntimeError(f"找不到本地模型文件：{model}")

    emit("thought", "正在启动本地模型，首次加载约需十几秒，请稍候…")
    subprocess.Popen(
        [str(server), "-m", str(model), "--port", str(port), "-t", "4", "--no-warmup"],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    for _ in range(120):
        time.sleep(1)
        if alive():
            return
    raise RuntimeError("本地模型服务启动超时，请检查模型文件是否完整。")


def web_search(query: str, limit: int = 5) -> str:
    """联网搜索：抓 Bing，失败再试 DuckDuckGo（可选依赖）。"""
    query = (query or "").strip()
    if not query:
        return "错误：搜索关键词为空"

    error = ""
    try:
        html = requests.get(
            "https://cn.bing.com/search", params={"q": query},
            headers={"User-Agent": "Mozilla/5.0"}, timeout=15,
        ).text
        soup = BeautifulSoup(html, "html.parser")
        items = []
        for li in soup.select("li.b_algo")[:limit]:
            a = li.select_one("h2 a")
            if not a:
                continue
            p = li.select_one(".b_caption p") or li.select_one("p")
            desc = p.get_text(" ", strip=True) if p else ""
            items.append(f"- {a.get_text(' ', strip=True)}\n  {a.get('href', '')}\n  {desc}")
        if items:
            return "\n".join(items)
        error = "Bing 未找到结果"
    except Exception as e:
        error = f"Bing: {e}"

    try:
        from ddgs import DDGS  # 可选：没装也不影响主功能
        with DDGS() as d:
            rows = list(d.text(query, max_results=limit))
        if rows:
            return "\n".join(
                f"- {r.get('title', '')}\n  {r.get('href', '')}\n  {r.get('body', '')}" for r in rows
            )
    except Exception as e:
        return f"搜索失败：{error}；DuckDuckGo: {e}"
    return f"搜索失败：{error}；DuckDuckGo 未找到结果"
