"""配置与数据都放在用户目录：只复制一个 exe 到任何位置都能直接用。"""
import json
import os
import sys
from pathlib import Path

HOME = Path(os.environ.get("USERPROFILE") or Path.home()) / ".ai_agent"
HOME.mkdir(parents=True, exist_ok=True)
CONFIG_FILE = HOME / "config.json"   # 密钥等设置（不在 exe 旁边）
MEMORY_FILE = HOME / "memory.json"   # 对话与任务进度

DEFAULT = {
    "backend": "local",              # local=本机模型（默认），cloud=云端 API
    "local_model": str(HOME / "models" / "qwen2.5-1.5b-q4_k_m.gguf"),
    "local_runtime": str(HOME / "runtime" / "llama-server.exe"),
    "local_port": 8080,
    "api_key": "",                   # 仅云端模式需要
    "base_url": "https://api.deepseek.com/v1",
    "model": "deepseek-chat",
    "max_steps": 12,
    "work_dir": "",                  # 留空表示 exe 所在目录
}


def exe_dir() -> Path:
    """exe 所在目录；源码运行时为源码目录。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def load() -> dict:
    data = dict(DEFAULT)
    if CONFIG_FILE.exists():
        try:
            data.update(json.loads(CONFIG_FILE.read_text("utf-8")))
        except Exception:
            pass
    return data


def save(data: dict) -> None:
    CONFIG_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
