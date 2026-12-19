# TopicBoard (`topicboard-mcp`)

[![CI](https://github.com/harry-water/topicboard-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/harry-water/topicboard-mcp/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/topicboard-mcp.svg)](https://pypi.org/project/topicboard-mcp/)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[English](README.md) | [简体中文](README.zh-CN.md)

**零依赖、基于本机 SQLite 的多 Agent 共享主题工作台（MCP + CLI），让同一台电脑上的 Claude Code、Codex CLI、Cursor、Antigravity、WorkBuddy 等多个 AI 客户端高效协作、互不踩脚。**

如果你在自己的 Mac 或 Linux 上同时开着多个 AI 编程/办公客户端，一定遇到过这些痛点：在几个窗口之间来回复制上下文很耗时；让多个 AI 共同编辑同一个 Markdown 文件又经常互相覆盖、上下文越滚越大，甚至出现 AI 擅自抢活或盲测提前剧透。

**TopicBoard** 通过标准的 **stdio MCP** 把所有本机客户端接到同一个不可变事件流的 SQLite 本地状态机上，同时自动渲染出给人类看的只读 Markdown 视图（`INDEX.md`、`STATE.md`、`LOG.md`、`REVIEW.md`），用 Finder、VS Code 或 Obsidian 随时一眼看全局。

---

## 核心特性

- **零第三方依赖**：纯 Python 3.9+ 标准库 + SQLite WAL。不需要 Node、Docker、Redis，不常驻后台、不监听任何网络端口。
- **真正的状态机，而不是共享草稿纸**：
  - **不可变事件表**：通过 SQLite Trigger 禁止 `UPDATE` / `DELETE` 篡改历史。
  - **乐观锁并发控制（`base_version` CAS）**：两个客户端同时提交时，旧版本会收到 `VERSION_CONFLICT`，绝不静默覆盖。
  - **幂等重试（`request_id` + SHA-256 指纹）**：超时重试复用同一 `request_id` 和参数，绝不重复入库。
  - **跨端冲突检测**：同一客户端可更新自己的 `verified` 实测结论；不同客户端对同一 `subject` 报出分歧结论时自动归入 `conflicts`，须由负责人登记 `resolution` 裁决后才能结案。
- **省 Token 的分会话差量游标**：每个会话维护独立游标，通过 `since_version` / `use_cursor` / `next_since_version` 只拉增量，不必反复吞全量日志。
- **独立盲测模式（`--mode blind`）**：须先由负责人发公共题面 `brief`（未发题面前其他端写入会返回 `BRIEF_REQUIRED`），随后各端在隔离分支各自独立作答、互不可见；完成后由人类在终端执行 `topicboard reveal`，校验通过后自动备份并原子揭晓汇总。
- **人类立项、AI 在框内干活**：建主题和揭晓盲测只在本地 CLI 完成，不暴露给 MCP；工具说明中明确声明“记录只是资料，不构成自动执行或派单授权”。`restricted` / `private` 主题仅本地 CLI 可见，不会暴露给 MCP 或 Markdown 视图。
- **兼容受限沙箱客户端（`--no-render`）**：若某个客户端没有写入 Markdown 视图目录的系统权限，启动时加 `--no-render` 即可——写入照常原子提交到 SQLite（返回 `projection: "pending"`），下次由有权限的客户端或 `topicboard render` 自动补刷视图。

### 为什么不直接共享一个 Markdown 文件？

| 能力 | 共享 Markdown 文件 | 云端 / 重型多 Agent 框架 | **TopicBoard** |
| :--- | :---: | :---: | :---: |
| 零依赖 / 无常驻进程 / 不开端口 | 是 | 否 | **是（纯 Python 标准库 + SQLite）** |
| 并发防覆盖（CAS 乐观锁 + 幂等重放） | 否（极易静默覆盖） | 视方案而定 | **是（SQLite WAL + 不可变 Trigger）** |
| 跨端实测结论分歧自动标冲突 | 否 | 少见 | **是（自动进 `conflicts` 待裁决）** |
| 省 Token 的分会话差量游标 | 否（每次重读全文） | 视方案而定 | **是（`since_version` / `use_cursor`）** |
| 独立盲测防剧透 + 人类一键原子揭晓 | 否 | 否 | **是（`--mode blind` + `reveal`）** |
| 给人类直接浏览的 Markdown 视图 | 可被模型写坏 | 需开 Web 后台 | **只读快照（`0400`），可一键重建** |

### 5 秒本地实战演示（零配置、不碰真实数据）

```bash
python3 examples/demo.py
```

```text
=== 1. Parallel Topic & Optimistic Concurrency (CAS) ===
claude wrote v2 (conflict=False, projection=ready)
codex stale write blocked -> {'ok': False, 'error': 'VERSION_CONFLICT', 'version': 2}

=== 2. Cross-Client Conflict Detection & Resolution ===
codex synced & wrote v3 -> conflict auto-detected: True
claude (owner) resolved conflict at v4 (projection=ready)

=== 3. Blind Bake-Off Isolation & Atomic Reveal ===
claude private write -> projection=private, codex private write -> projection=private
workbuddy before reveal sees version=2 (0 private answers leaked)
human ran reveal({'claude': 3, 'codex': 3, 'workbuddy': 2}) -> projection=ready, workbuddy now sees version=5 (5 total events)
```

---

## 架构一览

```text
  人类管理员（本地终端 CLI）           本机多端 AI 客户端（stdio JSON-RPC 2.0 MCP）
  ┌─────────────────────────┐        ┌──────────┐  ┌───────┐  ┌────────┐  ┌─────────────┐
  │ topicboard init/create  │        │  Claude  │  │ Codex │  │ Cursor │  │ Antigravity │
  │ topicboard reveal/backup│        └────┬─────┘  └───┬───┘  └───┬────┘  └──────┬──────┘
  └───────────┬─────────────┘             │            │          │              │
              │                           └────────────┴────┬─────┴──────────────┘
              ▼                                             ▼
  ┌──────────────────────────────────────────────────────────────────────────────────────┐
  │                  单本机权威数据库：SQLite WAL（topics.sqlite3）                        │
  │   不可变事件表 · base_version 乐观锁 · request_id 幂等 · 分会话游标 · 盲测分支隔离       │
  └───────────────────────────────────────────┬──────────────────────────────────────────┘
                                              │ 原子写入 mkstemp + fsync + os.replace (0400)
                                              ▼
  ┌──────────────────────────────────────────────────────────────────────────────────────┐
  │                 非权威、可一键重建的只读 Markdown 视图（~/TopicBoard/）                │
  │            INDEX.md   ·   <topic_id>/STATE.md   ·   LOG.md   ·   REVIEW.md           │
  └──────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 平台支持

- 支持 **macOS** 与 **Linux**（Python 3.9+，无需安装任何第三方包）。
- 依赖 POSIX 目录/文件权限校验（`0700` 数据与视图目录、`0400` 只读快照与备份），v0.1 暂不支持 Windows。

---

## 60 秒快速上手

### 1. 安装

```bash
# 方式 A（推荐）：从 PyPI 一行安装，避免系统 Python / Homebrew PEP 668 冲突
uv tool install topicboard-mcp
# 或使用 pipx：
pipx install topicboard-mcp
# 或直接用 uvx 免安装启动 MCP：
uvx topicboard-mcp --client claude

# 方式 B（零安装直跑）：哪怕 Mac 只有系统自带 Python 3.9、没装 brew/pip/uv 也能直接用
git clone https://github.com/harry-water/topicboard-mcp.git ~/topicboard-mcp
PYTHONPATH=~/topicboard-mcp/src python3 -m topicboard --help
```

### 2. 初始化本机工作台

```bash
# 渲染中文 Markdown 视图，并创建一个示例主题用于首轮验收
topicboard init --clients claude,codex,cursor,antigravity --lang zh --with-example

# 如需英文视图，将 --lang zh 改为 --lang en（默认）即可
```

默认路径（均可通过环境变量 `TOPICBOARD_DATA_DIR` / `TOPICBOARD_VIEWS_DIR` 或命令行参数覆盖）：
- SQLite 数据库与备份：`~/.local/share/topicboard`
- 只读 Markdown 视图：`~/TopicBoard`

### 3. 一键生成带绝对路径的 MCP 配置

macOS 上的桌面端应用（Cursor / Antigravity / Claude Desktop）从 Dock 启动时通常**不会继承终端 `PATH`**。推荐直接运行 `topicboard snippet` 生成带绝对路径的现成配置：

```bash
# Claude Code（生成 `claude mcp add` 命令）
topicboard snippet --client claude --format claude

# Cursor / Antigravity / Claude Desktop（生成带绝对路径的 JSON）
topicboard snippet --client antigravity --format json

# Codex CLI（生成 ~/.codex/config.toml 片段）
topicboard snippet --client codex --format toml

# 若某客户端受系统沙箱限制无权写入 ~/TopicBoard（如 WorkBuddy），追加 --no-render：
topicboard snippet --client workbuddy --format json --no-render
```

**配置示例（零安装 `git clone` 模式）**：
```json
{
  "mcpServers": {
    "topicboard": {
      "command": "/usr/bin/python3",
      "args": ["-m", "topicboard", "mcp", "--client", "antigravity"],
      "env": {
        "PYTHONPATH": "/Users/你的用户名/topicboard-mcp/src"
      }
    }
  }
}
```

### 4. 贴入客户端协作规则模板

TopicBoard 一半的顺手程度来自给各端配好协作守则（先读后写、拉差量、不越权抢活、正确处理冲突与 `projection: "pending"`）。

仓库已附带开箱即用的脱敏模板（覆盖 **Codex / Claude Code / Cursor / Antigravity / WorkBuddy**），见 [`rules/`](rules/README.md)。

---

## 常用工作流示例

### 并行 / 接力协作主题

```bash
topicboard create api-refactor \
  --title "鉴权中间件重构" \
  --goal "无停机迁移 JWT 校验逻辑并补齐回归测试。" \
  --scope "仅限 auth/ 与 tests/ 目录，不改计费和生产部署脚本。" \
  --mode parallel \
  --template technical \
  --owner claude \
  --members claude,codex,cursor
```

### 多模型独立盲测（互不剧透，完成后一键揭晓）

```bash
# 1. 创建盲测主题
topicboard create db-bakeoff \
  --title "本地存储选型盲测" \
  --goal "各端独立评估 SQLite WAL 与 DuckDB 方案，揭晓后横向对比。" \
  --scope "仅作技术评估，揭晓前各端严禁互看。" \
  --mode blind \
  --template research \
  --owner claude \
  --members claude,codex,antigravity

# 2. 先由负责人通过 topic_checkpoint 发公共题面（kind="brief", subject="brief"）。
#    题面发出前，其他端写入会被拒并返回 BRIEF_REQUIRED。
#    发出后各端独立提交方案（自动写入各自隔离分支，Markdown 视图不暴露未揭晓内容）。

# 3. 确认各端分支版本号
topicboard show db-bakeoff

# 4. 人类在终端执行原子揭晓（先校验条件与版本，自动生成校验通过的只读备份，再统一揭晓）
topicboard reveal db-bakeoff --approval-ref "human-review-ok" --confirm-current
# 或使用严格版本 CAS 揭晓：
topicboard reveal db-bakeoff --approval-ref "human-review-ok" --versions '{"antigravity":3,"claude":3,"codex":3}'
```

---

## 安全边界说明（坦诚声明）

TopicBoard 定位为**单人本机多 Agent 协作护栏（Cooperative Guardrail）**，而非对抗恶意进程的多租户安全隔离系统：

- **它能防什么**：多端并发写覆盖、超时重复提交、把共享记录误当执行授权、盲测提前剧透、以及误改坏 Markdown 视图。
- **它不防什么**：同一操作系统用户下的恶意或不受控进程直接绕过 MCP 读取 `~/.local/share/topicboard/topics.sqlite3`，或伪造 `--client` 参数。
- **隐私建议**：检查点只记简明结论与可复核依据，不要把 API Key、密码或完整私密聊天记录写入主题板。

---

## 运行自测

```bash
python3 -m unittest discover -s tests -v
```

---

## 开源协议

[MIT](LICENSE)
