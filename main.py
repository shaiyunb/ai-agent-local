"""入口：启动图形界面（单文件 exe 也是从这里启动）。"""
import bundle


def _prepare():
    """首次运行时释放 exe 内置的本地模型，显示简单进度。"""
    def plain():
        bundle.ensure()

    try:
        import tkinter as tk

        root = tk.Tk()
        root.title("正在准备本地模型")
        root.geometry("440x100+0+0")
        root.resizable(False, False)
        root.attributes("-topmost", True)
        label = tk.Label(
            root,
            text="首次运行：正在释放本地模型（约 1.2 GB），请稍候…",
            font=("Microsoft YaHei UI", 10),
            wraplength=410,
        )
        label.pack(expand=True, fill="x", padx=16)
        root.update()

        def progress(name):
            label.config(text="正在释放：" + name)
            root.update_idletasks()

        bundle.ensure(progress)
        root.destroy()
    except Exception:
        plain()


if __name__ == "__main__":
    _prepare()
    from ui import App

    App().run()
