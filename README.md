# Cursor / Codex Manager

Windows 本地工具：两个独立工作台，分别管理 **Cursor** 与 **Codex**，互不串数据。

> 会读写本机 Cursor / Codex 用户数据。删除前请退出对应软件。作者不对数据损坏负责——硬删前会做轻量备份，但仍建议自行留底。

## 功能

顶部切换 **Cursor 工作台** / **Codex 工作台**，两边操作隔离。

### Cursor 工作台

| 页                 | 说明                                                                                  |
| ------------------ | ------------------------------------------------------------------------------------- |
| 工作区 → 身份清单  | 列出文件夹 / `.code-workspace` / Untitled 等身份、磁盘位置、对话数                    |
| 工作区 → 迁移/合并 | 把选中（或全部）对话改绑到另一个工作区身份                                            |
| 工作区 → 清理      | 清 Recents / workspaceStorage；硬删可连带对话与 `~/.cursor/projects` 旁路（不删源码） |
| 对话               | 按项目归档 / 硬删；可选删 `agent-transcripts`                                         |
| 标题               | 补缺对话标题                                                                          |
| 维护               | `state.vscdb` 体积与 VACUUM                                                           |

### Codex 工作台

| 页            | 说明                                                  |
| ------------- | ----------------------------------------------------- |
| 项目 / 工作区 | 按会话 `cwd` 列出项目位置与会话数；可改绑会话到新目录 |
| 会话          | 按项目归档 / 硬删 `~/.codex/sessions`                 |
| 同步          | Codex「Keep imports in sync」                         |
| MCP           | Cursor ↔ Codex MCP 对照（只读）                       |

Cursor 硬删对话不会动 Codex 会话；Codex 硬删会话不会动 Cursor `state.vscdb`。

写入前若检测到 Cursor / Codex 在跑，页面与侧栏提供 **一键退出**（先尝试正常关闭，超时或勾选「强制结束」再 `taskkill /F`）。

适配较新 Cursor：`composerHeaders` 独立 SQLite 表。

硬删对话后 **文件体积不会立刻变小**，请到「维护」页压缩。`agentKv:blob:*` 不含 composerId，无法随单条对话精确回收。

## 环境

- Windows 10/11
- Python 3.10+
- 已安装 Cursor（对话库在 `%APPDATA%\Cursor`、junction 目标，或 `data/user_data_path.txt`）

```bash
pip install -r requirements.txt
```

## 启动

| 方式                       | 说明                                   |
| -------------------------- | -------------------------------------- |
| 双击 `open.vbs`            | 无黑窗；会重启占用 8501 的旧进程再打开 |
| `open.bat` / `run.bat`     | 控制台可见                             |
| `python launch.py`         | 同上                                   |
| `python launch.py --reuse` | 若已在跑则只开浏览器                   |

浏览器打开：http://127.0.0.1:8501

可选开机启动：`install_startup.ps1`

## 自定义 Cursor 用户数据目录

默认自动找 `%APPDATA%\Cursor`（含 junction / symlink）。

若你的 profile 不在默认位置，任选其一：

1. 环境变量：`CURSOR_USER_DATA_DIR=D:\path\to\your\user-data`
2. 本地文件（勿提交）：`data/user_data_path.txt` 写一行绝对路径

## 备份

归档 / 硬删 / 清工作区前会写入 `data/backups/`（headers + composerData 等，**不含**巨型 bubble 正文）。  
该目录已在 `.gitignore` 中，**请勿把备份推到公开仓库**。

## 隐私

上传 GitHub 前请确认：

- 不要提交 `data/backups/`、`data/streamlit.log`、本机路径覆盖文件
- 备份里可能含对话标题、工作区路径、加密相关字段

## License

MIT（可按需自行更换）
