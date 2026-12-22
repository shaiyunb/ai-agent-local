"""记忆：保存对话消息和任务步骤，重启程序后仍能接着上次的进度。"""
import json
from pathlib import Path


class Memory:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.messages = []  # [{"role": "user"/"assistant", "content": "..."}]
        self.tasks = []     # [{"step": "步骤", "status": "待办/进行中/已完成"}]
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text("utf-8"))
                self.messages = data.get("messages", [])[-40:]  # 只保留最近 40 条
                self.tasks = data.get("tasks", [])
            except Exception:
                pass  # 存档损坏就当新对话处理

    def add(self, role: str, content) -> None:
        self.messages.append({"role": role, "content": str(content)})
        self.save()

    def set_tasks(self, tasks) -> None:
        """由模型给出完整任务列表，这里做一次清洗。"""
        clean = []
        for t in tasks or []:
            if isinstance(t, str):
                clean.append({"step": t, "status": "待办"})
            elif isinstance(t, dict) and t.get("step"):
                clean.append({"step": str(t["step"]), "status": str(t.get("status", "待办"))})
        self.tasks = clean
        self.save()

    def show_tasks(self) -> str:
        if not self.tasks:
            return "（暂无任务步骤）"
        return "\n".join(
            f"  [{i + 1}/{len(self.tasks)}] [{t.get('status', '待办')}] {t.get('step', '')}"
            for i, t in enumerate(self.tasks)
        )

    def save(self) -> None:
        data = {"messages": self.messages[-40:], "tasks": self.tasks}
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")

    def clear(self) -> None:
        self.messages.clear()
        self.tasks.clear()
        if self.path.exists():
            self.path.unlink()
