# TopicBoard (`topicboard-mcp`)

[![CI](https://github.com/harry-water/topicboard-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/harry-water/topicboard-mcp/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/topicboard-mcp.svg)](https://pypi.org/project/topicboard-mcp/)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://github.com/harry-water/topicboard-mcp/blob/main/LICENSE)

[English](https://github.com/harry-water/topicboard-mcp#readme) | [简体中文](https://github.com/harry-water/topicboard-mcp/blob/main/README.zh-CN.md)

**在一个 AI 工具里开始工作，换到另一个工具就能接着做。**

由你主导，在一块本地看板上完成 Codex、Antigravity 与 WorkBuddy 的真实交接。

[![Codex 登记事实，Antigravity 写英文，WorkBuddy 核对并写中文，Codex 验收两稿。](https://raw.githubusercontent.com/harry-water/topicboard-mcp/main/docs/media/topicboard-relay.gif)](https://github.com/harry-water/topicboard-mcp/releases/download/v0.1.2/topicboard-relay.mp4)

**[下载 40 秒演示视频（MP4）](https://github.com/harry-water/topicboard-mcp/releases/download/v0.1.2/topicboard-relay.mp4)** · TopicBoard 0.1.2

这段视频的中英文说明就是接力成果。Codex 核实事实，Antigravity 在 v4 写下英文，WorkBuddy 在 v7 引用英文原句并提交中文，Codex 在 v9 验收收尾。

演示在同一台 Mac 上逐端发起，剪去了等待时间。画面包括 Antigravity 和 WorkBuddy 桌面录屏，以及 Codex `app-server` 的实际输出回放。

每个客户端通过独立的 stdio MCP 进程连接同一台电脑上的 SQLite 数据库。你可以在只读 Markdown 文件里查看进度。支持 macOS 和 Linux，运行时只用 Python 3.9+ 标准库，无需常驻服务、网络端口或云账号。

## 无需安装 AI 应用，试跑模拟接力

```sh
git clone https://github.com/harry-water/topicboard-mcp.git
cd topicboard-mcp
python3 examples/relay.py
```

[接力演示](https://github.com/harry-water/topicboard-mcp/blob/main/examples/relay.py)用临时数据库启动三个独立 MCP 进程，模拟三款客户端的请求，逐步核对结果，无需安装 AI 应用。

| 版本 | 可以看到的结果 |
|---|---|
| v2 | Codex 登记分工，Antigravity 读到自己负责的事项。 |
| v4 | WorkBuddy 只收到一条新增记录。另一端重试 v3，版本仍为 v4。 |
| v5 | 两端同时按 v4 提交，只有一端成功，另一端收到版本冲突提示。 |
| v7 | Codex 解除分工并结案，WorkBuddy 读回结案状态。 |

在同一源码目录执行 `python3 examples/demo.py` 还可以体验冲突裁决和独立盲测。

## 让自己的工具接上同一个工作台

### 安装和初始化

用 `uv tool install topicboard-mcp` 或 `pipx install topicboard-mcp` 安装，确保命令所在目录已加入 PATH。已有工作台请先执行 `topicboard backup`，再用 `uv tool upgrade topicboard-mcp` 或 `pipx upgrade topicboard-mcp` 升级。等手上任务结束再重连各客户端。0.1.1 数据库格式保持不变。

新建工作台时只列出要参与的客户端。每个工具取一个**不同的小写名称**，第一个名称是示例主题的负责人。

```sh
topicboard init --clients codex,antigravity,workbuddy --lang zh --with-example
topicboard snippet --client codex --format toml
topicboard snippet --client antigravity --format json
topicboard snippet --client workbuddy --format json --no-render
```

把生成的配置分别放到对应客户端的 MCP 设置里。Claude Code 用 `--format claude`，Cursor 用 `--format json`。配置会带上实际的数据目录和视图目录。若使用自定义目录，生成配置时也要使用相同的环境变量或显式路径。不同工作台请各用独立的视图目录。

- 数据库、配置和备份默认位于 `~/.local/share/topicboard`，可用 `TOPICBOARD_DATA_DIR` 或 `--data-dir` 指定。Markdown 默认位于 `~/TopicBoard`，可用 `TOPICBOARD_VIEWS_DIR` 或 `--views-dir` 指定。
- 客户端可以写数据库、没有视图目录写权限时，使用 `--no-render`，由有权限的客户端补刷视图。
- 让各端分别调用 `topic_list`，都应看到 `welcome-topic`。再次初始化不会更改原主题成员。如果有一端看不到，先核对名称和路径，再用正确的成员名单新建主题。

### 只用 uvx 临时运行

也可以只走下面这条路径。先初始化，再用 `--uvx` 为各端生成配置，以免引用临时缓存。最后一行是 MCP 客户端通过标准输入输出启动服务时使用的命令。

```sh
uvx --from topicboard-mcp topicboard init --clients codex,antigravity,workbuddy --lang zh --with-example
uvx --from topicboard-mcp topicboard snippet --client codex --format toml --uvx
uvx topicboard-mcp --client codex
```

从源码运行时，在仓库目录把前面安装版示例里的 `topicboard` 换成 `PYTHONPATH="$PWD/src" python3 -m topicboard`。从 MCP 目录接入也要填写 `--client`。尚未建库时可以发现工具，实际调用会提示 `NOT_INITIALIZED`。请先核实目录，再决定是否新建。

## 第一次交接可以这样做

由人在终端创建主题。

```sh
topicboard create release-review --mode relay --title "版本复核" \
  --goal "核对构建结果，列出遗留问题" --scope "只做本地测试，禁止发布" \
  --owner codex --members codex,antigravity,workbuddy
```

依次把下面的要求交给各端。长期使用可参考[五种客户端的协作规则](https://github.com/harry-water/topicboard-mcp/tree/main/rules)。

1. **Codex**　读取 `release-review`，执行约定的本地测试，写一条包含结果、依据和下一步的检查点。登记 `test-review` 由 Antigravity 负责。
2. **Antigravity**　核对目标和当前分工，复查 `test-review` 的证据，交回简短结论。核对同一件事沿用相同的事项名。
3. **WorkBuddy**　读取状态，向我汇总结果。再次接续时先从上次确认的版本补读增量，再核对当前状态。
4. **Codex**　经我确认后处理分歧、解除分工并结案，回读最终版本和 `REVIEW.md`。

分工只记录责任。它不会自动启动其他工具、授予操作权限或锁定源文件。下一端由你启动，记录里请勿粘贴密钥和私人日志。

## 接力时要留意的规则

- **并发与重试**　写入会在事务内核对 `base_version`。遇到 `VERSION_CONFLICT`，先补读并判断是否仍要提交，调整内容后使用新请求号。上次结果不明时，沿用相同请求号和原参数重试。
- **接续**　每个会话使用独立、稳定的匿名编号。断线后从最后确认的 `since_version` 开始，按 `next_since_version` 翻到 `has_more=false`。服务器生成响应即推进游标，不保证客户端已收到。差量不含状态，普通读取会列出全部有效分工，其他摘要可能折叠在 `state.omitted`。
- **冲突**　各端可更新自己的实测结论。系统会保留其他来源的最新结论，继续核对负责人登记的决定和裁决。出现分歧时暂停结案，待负责人登记裁决。新一轮实验使用新事项名。默认逐字比较摘要，对 `p99 is 18ms` 与 `p99 = 18 ms` 等简单时长表述做有限归一化。系统无法自动理解任意自然语言或验证证据真假。
- **回执**　建题或揭晓返回 `committed: true` 且 `projection: pending` 说明已经提交。若执行的是揭晓，成员此时已能看到答案。请用 `topicboard show` 核对，修复视图访问后在同一工作台执行 `topicboard render`，不要重复操作。
- **可见范围**　`shared` 和 `public` 在 MCP 内限成员访问。即使只有部分成员参加，生成的 Markdown 也在公共视图目录，具备目录读取权限的程序都能看到。`restricted` 和 `private` 为冻结主题，仅本机 CLI 可见。揭晓前盲测答案不写入共享视图。

## 多模型独立盲测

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

## 信任边界

适用于同一系统账号下彼此信任的客户端。名称由启动参数声明，能访问本机文件的程序可能直接读取数据库、备份、视图，也可以使用其他端的名称。请把敏感材料留在原处，由人通过本机 CLI 决定建题和揭晓。

## 运行自测

```bash
python3 -m unittest discover -s tests -v
```

---

## 开源协议

[MIT](https://github.com/harry-water/topicboard-mcp/blob/main/LICENSE)
