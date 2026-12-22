"""图形界面：浅色卡片风格，聊天记录 + 任务进度 + 终端确认弹窗。"""
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk
from tkinter.scrolledtext import ScrolledText

import config
import memory
from agent_core import Agent

FONT = "Microsoft YaHei UI"
BG, CARD, BORDER = "#F4F6FB", "#FFFFFF", "#E5E7EB"
TEXT, MUTED = "#1F2937", "#6B7280"
PRIMARY, PRIMARY_DARK = "#2563EB", "#1D4ED8"
GREEN, RED, AMBER, PURPLE = "#059669", "#DC2626", "#B45309", "#7C3AED"


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("本地智能体 Agent")
        self.root.geometry("1120x760")
        self.root.minsize(920, 620)
        self.root.configure(bg=BG)
        self.settings = config.load()
        self.q = queue.Queue()
        self.running = False
        self._build()
        self._restore()
        self.root.after(150, self._poll)
        if self.settings.get("backend", "local") == "cloud" and not self.settings.get("api_key"):
            self.root.after(400, self.open_settings)

    def run(self):
        self.root.mainloop()

    # ---------- 界面搭建 ----------
    def _flat_button(self, parent, text, command, bg=CARD, fg=TEXT, width=None):
        btn = tk.Button(parent, text=text, command=command, bg=bg, fg=fg,
                        activebackground=PRIMARY_DARK if bg == PRIMARY else "#EEF2FF",
                        activeforeground="white" if bg == PRIMARY else PRIMARY,
                        relief="flat", bd=0, cursor="hand2", font=(FONT, 10), width=width)
        return btn

    def _build(self):
        # 顶部标题栏
        top = tk.Frame(self.root, bg=CARD, height=72)
        top.pack(fill="x")
        top.pack_propagate(False)
        tk.Label(top, text="本地智能体 Agent", font=(FONT, 16, "bold"), fg=TEXT, bg=CARD).pack(
            anchor="w", padx=22, pady=(12, 0))
        tk.Label(top, text="自主规划 · 联网搜索 · 本机终端（执行前确认）",
                 font=(FONT, 9), fg=MUTED, bg=CARD).pack(anchor="w", padx=22)
        for text, cmd, bg, fg in [
            ("设置", self.open_settings, "#EEF2FF", PRIMARY),
            ("帮助", self.open_help, "#EEF2FF", PRIMARY),
            ("清空", self.clear_memory, "#FEE2E2", RED),
        ]:
            self._flat_button(top, text, cmd, bg, fg, width=6).place(relx=1.0, x=-22 - {"设置": 0, "帮助": 76, "清空": 152}[text], y=20)

        main = tk.Frame(self.root, bg=BG)
        main.pack(fill="both", expand=True, padx=14, pady=12)

        # 左侧聊天区
        left = tk.Frame(main, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        left.pack(side="left", fill="both", expand=True)
        self.chat = ScrolledText(left, wrap="word", relief="flat", bd=0, bg=CARD, fg=TEXT,
                                 font=(FONT, 10), padx=14, pady=12)
        self.chat.pack(fill="both", expand=True)
        self.chat.configure(state="disabled")
        self._config_tags()

        bottom = tk.Frame(left, bg=CARD, height=104)
        bottom.pack(fill="x")
        bottom.pack_propagate(False)
        self.input = tk.Text(bottom, height=3, wrap="word", relief="flat", bd=0,
                             bg="#F8FAFC", fg=TEXT, font=(FONT, 10), padx=10, pady=8)
        self.input.pack(side="left", fill="both", expand=True, padx=(14, 8), pady=12)
        self.input.bind("<Return>", self._on_return)
        self.send_btn = self._flat_button(bottom, "发送", self.send, PRIMARY, "white", width=8)
        self.send_btn.configure(font=(FONT, 10, "bold"), height=2)
        self.send_btn.pack(side="right", padx=(0, 14), pady=20)

        # 右侧任务进度
        right = tk.Frame(main, bg=CARD, width=300, highlightbackground=BORDER, highlightthickness=1)
        right.pack(side="right", fill="y", padx=(12, 0))
        right.pack_propagate(False)
        tk.Label(right, text="任务进度", font=(FONT, 12, "bold"), fg=TEXT, bg=CARD).pack(
            anchor="w", padx=16, pady=(16, 8))
        style = ttk.Style()
        style.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT,
                        rowheight=30, borderwidth=0, font=(FONT, 9))
        style.configure("Treeview.Heading", background="#EEF2FF", foreground=PRIMARY,
                        font=(FONT, 9, "bold"), relief="flat")
        style.map("Treeview", background=[("selected", "#DBEAFE")])
        self.tree = ttk.Treeview(right, columns=("status", "step"), show="headings", height=20)
        self.tree.heading("status", text="状态")
        self.tree.heading("step", text="步骤")
        self.tree.column("status", width=76, anchor="center")
        self.tree.column("step", width=200, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=10, pady=(0, 12))

        # 底部状态栏
        self.status_var = tk.StringVar()
        self.state_var = tk.StringVar(value="就绪")
        bar = tk.Frame(self.root, bg="#E9EDF5", height=28)
        bar.pack(fill="x", side="bottom")
        tk.Label(bar, textvariable=self.status_var, bg="#E9EDF5", fg=MUTED, font=(FONT, 8), anchor="w").pack(
            side="left", fill="x", expand=True, padx=12)
        tk.Label(bar, textvariable=self.state_var, bg="#E9EDF5", fg=PRIMARY, font=(FONT, 8, "bold")).pack(side="right", padx=12)
        self._update_status()

    def _config_tags(self):
        self.chat.tag_configure("user", foreground=PRIMARY, font=(FONT, 10, "bold"))
        self.chat.tag_configure("thought", foreground=MUTED, font=(FONT, 9))
        self.chat.tag_configure("plan", foreground=PRIMARY, background="#EFF6FF",
                                lmargin1=8, lmargin2=8, spacing1=4, spacing3=4)
        self.chat.tag_configure("search", foreground=PURPLE, font=(FONT, 10, "bold"))
        self.chat.tag_configure("cmd", foreground=AMBER, font=(FONT, 10, "bold"))
        self.chat.tag_configure("result", foreground="#374151", font=("Consolas", 9),
                                background="#F8FAFC", lmargin1=8, lmargin2=8, spacing1=4, spacing3=4)
        self.chat.tag_configure("answer", foreground=GREEN, font=(FONT, 10, "bold"))
        self.chat.tag_configure("finish", foreground=GREEN, background="#ECFDF5",
                                font=(FONT, 10, "bold"), lmargin1=8, lmargin2=8, spacing1=6, spacing3=6)
        self.chat.tag_configure("error", foreground=RED, font=(FONT, 10, "bold"))

    def _update_status(self):
        wd = self.settings.get("work_dir") or str(config.exe_dir())
        if self.settings.get("backend", "local") == "local":
            mode = "本地模型 " + Path(self.settings.get("local_model") or "").name
        else:
            mode = "云端 " + str(self.settings.get("model"))
        self.status_var.set(f"{mode}  ·  工作目录 {wd}  ·  配置与记忆 {config.HOME}")

    def _restore(self):
        m = memory.Memory(config.MEMORY_FILE)
        self.set_tasks(m.tasks)
        if m.messages:
            self.say("已恢复上次对话与任务进度。", "answer", "系统 · ")

    # ---------- 聊天与任务 ----------
    def say(self, text, tag="result", prefix=""):
        self.chat.configure(state="normal")
        self.chat.insert("end", prefix, tag)
        self.chat.insert("end", str(text) + "\n\n", tag)
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def set_tasks(self, tasks):
        for i in self.tree.get_children():
            self.tree.delete(i)
        for t in tasks or []:
            self.tree.insert("", "end", values=(t.get("status", "待办"), t.get("step", "")))

    def _on_return(self, event):
        if not (event.state & 1):  # 回车发送，Shift+回车换行
            self.send()
            return "break"

    def send(self):
        if self.running:
            self.say("上一条任务仍在执行，请稍候。", "error", "提示 · ")
            return
        task = self.input.get("1.0", "end").strip()
        if not task:
            return
        self.input.delete("1.0", "end")
        self.say(task, "user", "你 · ")
        self.settings = config.load()
        self._update_status()
        self.running = True
        self.send_btn.configure(state="disabled", text="运行中")
        self.state_var.set("正在执行…")
        threading.Thread(target=self._worker, args=(task,), daemon=True).start()

    def _worker(self, task):
        def emit(kind, data):
            self.q.put((kind, data))
        try:
            Agent(self.settings, emit).handle(task)
        except Exception as e:
            self.q.put(("error", f"运行异常：{e}"))
        finally:
            self.q.put(("done", None))

    # ---------- 事件轮询（界面线程） ----------
    def _poll(self):
        try:
            while True:
                kind, data = self.q.get_nowait()
                if kind == "thought":
                    self.say(data, "thought", "")
                elif kind == "plan":
                    self.set_tasks(data)
                    self.say(f"任务已拆解为 {len(data)} 步", "plan", "计划 · ")
                elif kind == "search":
                    self.say(f"关键词：{data['query']}", "search", "联网搜索 · ")
                    self.say(data["result"], "result", "")
                elif kind == "terminal_cmd":
                    self.say(data, "cmd", "请求执行 · ")
                elif kind == "terminal_result":
                    tag = "error" if str(data).startswith("已拒绝") else "result"
                    self.say(data, tag, "终端结果 · ")
                elif kind == "answer":
                    self.say(data, "answer", "智能体 · ")
                elif kind == "finish":
                    self.say(data, "finish", "完成 · ")
                    self.state_var.set("已完成")
                elif kind == "error":
                    self.say(data, "error", "提示 · ")
                elif kind == "confirm":
                    self._ask_confirm(data)
                elif kind == "done":
                    self.running = False
                    self.send_btn.configure(state="normal", text="发送")
                    if self.state_var.get() != "已完成":
                        self.state_var.set("就绪")
        except queue.Empty:
            pass
        self.root.after(120, self._poll)

    # ---------- 弹窗 ----------
    def _center(self, dlg, w, h):
        x = self.root.winfo_rootx() + (self.root.winfo_width() - w) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - h) // 2
        dlg.geometry(f"{w}x{h}+{max(x, 0)}+{max(y, 0)}")

    def _ask_confirm(self, payload):
        dlg = tk.Toplevel(self.root)
        dlg.title("终端执行确认")
        dlg.configure(bg=CARD)
        dlg.resizable(False, False)
        dlg.transient(self.root)
        dlg.grab_set()
        self._center(dlg, 640, 290)

        tk.Label(dlg, text="智能体请求执行以下命令", font=(FONT, 12, "bold"), fg=TEXT, bg=CARD).pack(
            anchor="w", padx=20, pady=(18, 4))
        tk.Label(dlg, text="请确认后再执行；高危命令已被自动拦截。", font=(FONT, 9), fg=MUTED, bg=CARD).pack(
            anchor="w", padx=20)
        box = ScrolledText(dlg, height=5, wrap="word", relief="flat", bd=0,
                           bg="#FFFBEB", fg=AMBER, font=("Consolas", 10), padx=10, pady=8)
        box.pack(fill="both", expand=True, padx=20, pady=12)
        box.insert("1.0", payload["command"])
        box.configure(state="disabled")

        btnf = tk.Frame(dlg, bg=CARD)
        btnf.pack(fill="x", padx=20, pady=(0, 18))
        def close(value):
            payload["box"]["answer"] = value
            payload["event"].set()
            dlg.destroy()
        self._flat_button(btnf, "拒绝", lambda: close(False), "#F3F4F6", TEXT, width=9).pack(side="right", padx=6)
        self._flat_button(btnf, "允许执行", lambda: close(True), PRIMARY, "white", width=10).pack(side="right", padx=6)
        self._flat_button(btnf, "始终允许", lambda: close("always"), GREEN, "white", width=10).pack(side="right", padx=6)
        dlg.protocol("WM_DELETE_WINDOW", lambda: close(False))
        # 不用 wait_window：事件轮询还要继续刷新界面，用户点击后设置事件即可

    def open_settings(self):
        dlg = tk.Toplevel(self.root)
        dlg.title("设置")
        dlg.configure(bg=CARD)
        dlg.resizable(False, False)
        dlg.transient(self.root)
        dlg.grab_set()
        self._center(dlg, 690, 480)

        tk.Label(dlg, text="运行设置", font=(FONT, 13, "bold"), fg=TEXT, bg=CARD).pack(anchor="w", padx=22, pady=(16, 2))
        tk.Label(dlg, text="默认本机运行，不需要联网和 API Key；可切换云端接口。",
                 font=(FONT, 9), fg=MUTED, bg=CARD).pack(anchor="w", padx=22, pady=(0, 8))
        form = tk.Frame(dlg, bg=CARD)
        form.pack(fill="x", padx=22)
        fields = [
            ("运行模式", "backend", "combo"),
            ("本地模型文件", "local_model", "file"),
            ("服务端口", "local_port", "text"),
            ("API Key", "api_key", "secret"),
            ("接口地址", "base_url", "text"),
            ("云端模型", "model", "text"),
            ("工作目录", "work_dir", "dir"),
            ("最大步数", "max_steps", "text"),
        ]
        entries = {}
        for i, (label, key, kind) in enumerate(fields):
            tk.Label(form, text=label, font=(FONT, 10), fg=TEXT, bg=CARD,
                     width=12, anchor="w").grid(row=i, column=0, pady=5)
            if kind == "combo":
                e = ttk.Combobox(form, values=["local", "cloud"], state="readonly",
                                 width=44, font=(FONT, 10))
                e.set(str(self.settings.get(key, "local")))
            else:
                e = tk.Entry(form, width=46, font=(FONT, 10),
                             show="*" if kind == "secret" else "",
                             relief="flat", bg="#F8FAFC")
                e.insert(0, str(self.settings.get(key, "")))
            e.grid(row=i, column=1, pady=5, ipady=4)
            entries[key] = e
            if kind == "file":
                self._flat_button(form, "浏览", lambda: self._browse(entries["local_model"], file=True),
                                  "#EEF2FF", PRIMARY, width=6).grid(row=i, column=2, padx=8)
            elif kind == "dir":
                self._flat_button(form, "浏览", lambda: self._browse(entries["work_dir"]),
                                  "#EEF2FF", PRIMARY, width=6).grid(row=i, column=2, padx=8)

        btnf = tk.Frame(dlg, bg=CARD)
        btnf.pack(fill="x", padx=22, pady=12)
        def save():
            new = dict(self.settings)
            for k, e in entries.items():
                new[k] = e.get().strip()
            for k in ("max_steps", "local_port"):
                try:
                    new[k] = int(new[k] or (12 if k == "max_steps" else 8080))
                except ValueError:
                    new[k] = 12 if k == "max_steps" else 8080
            config.save(new)
            self.settings = new
            self._update_status()
            dlg.destroy()
            self.say("设置已保存。", "answer", "系统 · ")
        self._flat_button(btnf, "取消", dlg.destroy, "#F3F4F6", TEXT, width=8).pack(side="right", padx=6)
        self._flat_button(btnf, "保存", save, PRIMARY, "white", width=8).pack(side="right", padx=6)

    def _browse(self, entry, file=False):
        if file:
            path = filedialog.askopenfilename(parent=self.root, filetypes=[("GGUF 模型", "*.gguf")])
        else:
            path = filedialog.askdirectory(parent=self.root)
        if path:
            entry.delete(0, "end")
            entry.insert(0, path)

    def open_help(self):
        dlg = tk.Toplevel(self.root)
        dlg.title("使用说明")
        dlg.configure(bg=CARD)
        dlg.transient(self.root)
        self._center(dlg, 640, 520)
        text = ScrolledText(dlg, wrap="word", relief="flat", bg=CARD, fg=TEXT,
                            font=(FONT, 10), padx=16, pady=12)
        text.pack(fill="both", expand=True, padx=12, pady=12)
        text.insert("1.0", """使用说明

1. 默认【本地模型】：Qwen2.5-1.5B，不需要联网、不需要 API Key。首次提问时会自动启动本地服务，约十几秒。
2. 想改用云端大模型：点【设置】，把运行模式改为 cloud，并填写 API Key（默认 DeepSeek）。
3. 输入任务后按回车发送；Shift + 回车换行。
4. 智能体会自己决定：直接回答 / 联网搜索 / 执行本机命令。
5. 执行命令前会弹出确认框：允许、拒绝、本次会话始终允许。
6. 右侧显示任务进度；设置与记忆保存在用户目录：
   " + str(config.HOME) + "
7. 本地模型文件也在该目录下 models / runtime 文件夹，exe 本身仍是单文件。本地模型约 1.1GB，回答速度取决于 CPU。

安全限制
格式化、磁盘操作、关机、递归删除、删注册表、下载即执行等命令直接拒绝。
这是保守的关键词拦截，不是沙箱，请勿把程序交给不可信的人。""")
        text.configure(state="disabled")

    def clear_memory(self):
        memory.Memory(config.MEMORY_FILE).clear()
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        self.chat.configure(state="disabled")
        self.set_tasks([])
        self.say("对话与任务记忆已清空。", "answer", "系统 · ")
