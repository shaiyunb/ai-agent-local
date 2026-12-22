# 本地智能体 Agent（模型内置 · 单 exe 版）

会自己拆解任务的桌面智能体：**本地模型、本地服务、程序本体全部打包在一个 exe 里**，不需要联网、不需要 API Key、不需要附带任何文件夹。默认调用内置的 Qwen2.5-1.5B 中文模型；也能在设置里切换到云端大模型。它会判断直接回答、联网搜索还是调用本机终端；命令执行前弹窗确认，高危命令直接拒绝；对话与任务进度自动保存。

## 一、怎么用

1. 只复制 `AIAgent.exe` 一个文件到任意电脑（Windows 10/11 64 位）。
2. 双击运行。**首次启动会显示“正在准备本地模型”**，把内置的运行时和模型释放到当前用户目录（约 1.2 GB，耗时约 20～30 秒），之后启动很快。
3. 直接输入任务，按回车发送；Shift + 回车换行。
4. 第一次提问会自动启动本地模型服务，加载约十几秒，之后直接对话。

默认就是本地模式。想用云端大模型：点右上角【设置】，把「运行模式」改为 `cloud`，填入 API Key（默认 DeepSeek），保存即可。

## 二、单文件包含什么

exe（约 1.26 GB）内部已包含：

- 程序本体（图形界面、规划逻辑、工具）
- llama.cpp CPU 运行时（本地服务与依赖 DLL）
- Qwen2.5-1.5B 中文量化模型 `qwen2.5-1.5b-q4_k_m.gguf`（约 1.1 GB）

首次运行时释放到 `%USERPROFILE%\.ai_agent\`（通常是 `C:\Users\你的用户名\.ai_agent\`）。**只复制 exe 就能用**；如果换电脑，那个用户目录会重新释放一份内置文件，不需要再下载模型。配置和记忆也都在那里，不放在 exe 旁边。

本机配置：8 GB 内存、无独立显卡，实测生成速度约 9～10 token/秒。本地小模型适合简单任务；复杂推理建议切云端模式。

## 三、界面说明

| 区域 | 作用 |
|------|------|
| 聊天区 | 按颜色区分：你的输入、思考过程、搜索结果、终端命令/结果、最终答复 |
| 右侧任务进度 | 模型拆解的步骤及状态（待办 / 进行中 / 已完成） |
| 顶部按钮 | 设置、帮助、清空记忆 |
| 底部状态栏 | 当前运行模式、模型、工作目录、配置位置 |

终端命令请求执行时会弹出确认框：**允许执行 / 拒绝 / 本次会话始终允许**。

## 四、安全限制

- 格式化、磁盘操作（`diskpart`、`dd`）、关机、递归删除（`rm -r`、`del /S`、`Remove-Item -Recurse`）、删注册表、下载即执行等命令**直接拒绝，不弹确认**。
- 其余命令必须点「允许执行」才运行；默认工作目录是 exe 所在目录。
- 单轮最多 12 次动作（可在设置里改），防止死循环。
- 这是保守的关键词拦截，不是沙箱，请勿把程序交给不可信的人。

## 五、源码运行与重新打包

本机 Python 3.13 没有 tkinter，打包使用 `D:\Py38\python.exe`（Python 3.8.10，自带 tkinter）：

```bat
cd /d C:\Users\Administrator\WorkBuddy\2026-11-30-18-15-45\ai_agent
D:\Py38\python.exe -m pip install -r requirements.txt
D:\Py38\python.exe main.py
D:\Py38\python.exe -m PyInstaller -F -w -n AIAgent --clean --noconfirm --hidden-import=bs4 --workpath build_gui --distpath dist_gui main.py
python pack_bundle.py dist_gui\AIAgent.exe "%USERPROFILE%\.ai_agent\runtime" "%USERPROFILE%\.ai_agent\models" D:\AI\AIAgent.exe
```

`pack_bundle.py` 负责把运行时和模型附加到 exe 尾部，并修补启动标记，保证仍是单文件可执行文件。

## 六、源码文件

| 文件 | 作用 |
|------|------|
| `main.py` | 入口；首次运行时显示释放进度 |
| `bundle.py` | 从 exe 尾部释放内置的运行时与模型 |
| `ui.py` | 图形界面：聊天、任务面板、设置/帮助/确认弹窗 |
| `agent_core.py` | 规划循环，通过事件把结果交给界面 |
| `tools.py` | 本地服务管理、联网搜索、终端执行、高危命令拦截 |
| `memory.py` | 对话与任务进度存档 |
| `config.py` | 用户目录配置读写（本地 / 云端） |
| `pack_bundle.py` | 开发用：生成内置模型的单文件 exe |

## 七、在 GitHub 上克隆后如何运行源码

本仓库只包含**源码**，不包含 1.2 GB 的内置模型（体积太大，无法放进 Git）。源码运行方式：

```bat
python -m pip install -r requirements.txt
python main.py
```

需要 **Python 3.8+ 且带 tkinter**（Windows 官方安装包自带）。默认走本地模型模式，需在本机准备 llama.cpp 运行时和 GGUF 模型，放到 `%USERPROFILE%\.ai_agent\runtime` 和 `\models`；没有本地模型时可在设置里切到 `cloud` 模式，填入任意 OpenAI 兼容 API 的 Key 即可使用。

想生成"单 exe 内置模型"版本，参照上方第五节，并用 `pack_bundle.py` 把运行时和模型附加到 exe 尾部。
