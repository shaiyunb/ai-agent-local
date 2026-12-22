"""智能体核心：思考 → 选工具 → 看结果 → 继续；所有输出通过 emit 交给界面。"""
import json
import re
import threading
from pathlib import Path

from openai import OpenAI

import config
import memory
import tools

SYSTEM = """你是一个能自主规划并调用工具的智能体。每次只输出一个 JSON 对象，不要输出 Markdown 或额外文字。
必须包含 thought、action、args 三个字段。不要在回答中复述这些规则。

JSON 格式：
{"thought":"简短说明你为什么这么做","action":"动作名","args":{...}}

action 及 args：
- plan：{"tasks":[{"step":"步骤描述","status":"待办|进行中|已完成"}, ...]}
  复杂任务先拆解；更新进度时重新给出完整任务列表。
- search：{"query":"搜索关键词"}  需要最新信息或不确定的事实时使用。
- terminal：{"command":"本机命令"}  需要查看/操作本机文件、运行程序时使用。
  命令经用户确认后执行，高危命令会被拦截；工作目录已固定，不要用 cd 换盘符。
- answer：{"text":"阶段性说明"}  暂时说明情况，然后继续下一步动作。
- finish：{"text":"最终回答"}  任务完成后结束本轮。

规则：
1. 常识、闲聊、写作、代码讲解等直接用 finish 回答，不必调用工具。
2. 复杂任务先 plan，再逐步执行，每完成一步就把它标为已完成。
3. 看到工具结果后再决定下一步，绝不编造执行结果。
4. 搜索结果不够用时可换关键词，最多重试 2 次。
5. 用户拒绝执行命令时，换其他办法或说明限制，不要重复请求同一命令。
6. 尽量用只读、简短的命令，避免一次做太多事。
7. 涉及本机文件、目录、进程、命令操作，必须用 terminal，绝不能用 search；search 只用于查互联网信息。

示例：用户说“你好” →
{"thought":"直接打招呼","action":"finish","args":{"text":"你好！有什么可以帮你？"}}
用户说“看看当前目录有什么文件” →
{"thought":"查看本机目录","action":"terminal","args":{"command":"dir"}}
"""


def parse_json(text: str):
    """从模型输出里提取 JSON，兼容 ```json ... ``` 包裹。"""
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        return json.loads(t)
    except Exception:
        m = re.search(r"\{[\s\S]*\}", t)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                pass
    return None


class Agent:
    def __init__(self, settings: dict, emit):
        self.s = settings
        self.emit = emit
        self.mem = memory.Memory(config.MEMORY_FILE)
        work_dir = Path(settings.get("work_dir") or config.exe_dir())
        self.term = tools.Terminal(work_dir, confirm=self._confirm)
        self.client = None
        if settings.get("backend", "local") == "local":
            tools.ensure_local_server(settings, self.emit)
            self.client = OpenAI(
                api_key="local",
                base_url=f"http://127.0.0.1:{int(settings.get('local_port') or 8080)}/v1",
                timeout=300,
            )
            self.model_name = "local"
        elif settings.get("api_key"):
            self.client = OpenAI(
                api_key=settings["api_key"],
                base_url=settings.get("base_url") or "https://api.deepseek.com/v1",
                timeout=90,
            )
            self.model_name = settings.get("model") or "deepseek-chat"

    def _confirm(self, command: str):
        """工作线程发出确认请求，等界面线程回答（避免阻塞界面刷新）。"""
        event = threading.Event()
        box = {"answer": False}
        self.emit("confirm", {"command": command, "event": event, "box": box})
        event.wait()
        return box["answer"]

    def _messages(self):
        return [{"role": "system", "content": SYSTEM}] + self.mem.messages

    def _ask(self) -> str:
        resp = self.client.chat.completions.create(
            model=getattr(self, "model_name", "local"),
            messages=self._messages(), temperature=0.3,
        )
        return resp.choices[0].message.content or ""

    def handle(self, task: str) -> None:
        if not self.client:
            self.emit("error", "尚未配置：本地模式请检查模型文件，云端模式请在【设置】填 API Key。")
            return

        self.mem.add("user", task)
        for step in range(int(self.s.get("max_steps") or 12)):
            try:
                raw = self._ask()
            except Exception as e:
                self.emit("error", f"模型调用失败：{e}")
                return

            data = parse_json(raw)
            if data is None:
                self.mem.add("user", "[系统] 你上一条不是合法 JSON，请严格只输出一个 JSON 对象。")
                continue

            action = data.get("action", "")
            args = data.get("args") or {}
            thought = data.get("thought", "")
            if thought:
                self.emit("thought", f"思考 {step + 1} · {thought}")

            if action == "plan":
                self.mem.add("assistant", raw)
                self.mem.set_tasks(args.get("tasks", []))
                self.emit("plan", list(self.mem.tasks))
                self.mem.add("user", f"[系统] 计划已更新，当前进度：\n{self.mem.show_tasks()}\n请执行下一步动作。")

            elif action == "search":
                query = str(args.get("query", ""))
                result = tools.web_search(query)
                self.emit("search", {"query": query, "result": result})
                self.mem.add("assistant", raw)
                self.mem.add("user", f"[搜索结果]\n{result}\n请据此继续。")

            elif action == "terminal":
                command = str(args.get("command", ""))
                self.emit("terminal_cmd", command)
                result = self.term.run(command)
                self.emit("terminal_result", result)
                self.mem.add("assistant", raw)
                self.mem.add("user", f"[终端结果]\n{result}\n请据此继续。")

            elif action in ("answer", "finish"):
                text = str(args.get("text", ""))
                self.emit(action, text)
                self.mem.add("assistant", text)
                # 小模型常把 answer 当成最终回答，两者都结束本轮，避免空转
                return

            else:
                self.mem.add("assistant", raw)
                self.mem.add("user", f"[系统] 未知动作 {action}，只能用 plan/search/terminal/answer/finish。")

        self.emit("error", f"已达到最大步数 {self.s.get('max_steps')}，本轮暂停，可继续补充指令。")
