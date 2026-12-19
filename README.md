<!-- mcp-name: io.github.harry-water/topicboard-mcp -->
# TopicBoard (`topicboard-mcp`)

[![CI](https://github.com/harry-water/topicboard-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/harry-water/topicboard-mcp/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/topicboard-mcp.svg)](https://pypi.org/project/topicboard-mcp/)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[English](README.md) | [简体中文](README.zh-CN.md)

**A zero-dependency, local SQLite-backed shared topic board (MCP + CLI) for running multiple AI coding agents together on one machine.**

If you use **Claude Code**, **Codex CLI**, **Cursor**, **Antigravity**, or **WorkBuddy** side-by-side on the same Mac or Linux machine, you know the friction: copy-pasting progress across chat windows burns time, while letting multiple agents edit a shared Markdown file leads to silent overwrites, bloated context, and runaway self-delegation.

**TopicBoard** gives all your local AI clients one structured, append-only SQLite state machine over standard **stdio MCP** — while automatically rendering clean, read-only Markdown views (`INDEX.md`, `STATE.md`, `LOG.md`, `REVIEW.md`) for you to read in Finder, VS Code, or Obsidian.

---

## Why TopicBoard?

- **Zero third-party dependencies**: Pure Python 3.9+ standard library + SQLite WAL. No Node, no Docker, no Redis, no background daemon, no open network ports.
- **Real concurrency control, not a shared scratchpad**:
  - **Immutable event log** protected by SQLite triggers (`UPDATE`/`DELETE` aborted).
  - **Optimistic concurrency (`base_version` CAS)** so two agents never silently overwrite each other.
  - **Idempotent retries (`request_id` + SHA-256 payload fingerprint)** so timeouts never double-post.
  - **Cross-client conflict detection**: the same client can refine its own `verified` claim, while disagreeing `verified` claims from different clients automatically enter `conflicts` until the topic owner records a `resolution`.
- **Token-efficient delta cursors**: Each session tracks its own cursor (`since_version` / `use_cursor` / `next_since_version`) instead of re-reading full logs every turn.
- **Blind evaluation mode (`--mode blind`)**: Owner posts a shared `brief` first (`BRIEF_REQUIRED` blocks early writes), then 2–4 clients independently solve it on isolated branches without peeking at each other — until you run `topicboard reveal` to take a verified backup and merge all answers atomically.
- **Human-in-the-loop by architecture**: Humans create topics and trigger blind reveals via the local CLI (`topicboard`). Agents can only read and post evidence-backed checkpoints inside `shared`/`public` topics you explicitly opened for them (`restricted`/`private` topics remain CLI-only).
- **Sandboxed client friendly (`--no-render`)**: If one of your AI clients runs in a restricted sandbox without write access to your Markdown folder, pass `--no-render` — writes still commit atomically to SQLite (`projection: "pending"`) and the next render-capable client (or `topicboard render`) flushes the views cleanly.

### How It Compares

| Capability | Shared Markdown File | Cloud / Multi-Agent Frameworks | **TopicBoard** |
| :--- | :---: | :---: | :---: |
| Zero dependencies / no daemon / no open ports | Yes | No | **Yes (Python stdlib + SQLite)** |
| Concurrent write safety (CAS + idempotency) | No (silent overwrites) | Varies | **Yes (SQLite WAL + Triggers)** |
| Cross-client conflict auto-detection | No | Rare | **Yes (`conflicts` + owner `resolution`)** |
| Token-efficient per-session delta paging | No (re-read whole file) | Varies | **Yes (`since_version` / `use_cursor`)** |
| Blind bake-off isolation + atomic human reveal | No | No | **Yes (`--mode blind` + `reveal`)** |
| Human-readable Markdown views | Editable (fragile) | Usually Web UI | **Read-only (`0400`), rebuildable** |

### 5-Second Live Demo (Zero Setup)

Try the full concurrency, conflict resolution, and blind-reveal flow locally without touching any real data directory:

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

## Architecture

```text
  Human (Terminal CLI)               Local AI Clients (stdio JSON-RPC 2.0 MCP)
  ┌─────────────────────────┐        ┌──────────┐  ┌───────┐  ┌────────┐  ┌─────────────┐
  │ topicboard init/create  │        │  Claude  │  │ Codex │  │ Cursor │  │ Antigravity │
  │ topicboard reveal/backup│        └────┬─────┘  └───┬───┘  └───┬────┘  └──────┬──────┘
  └───────────┬─────────────┘             │            │          │              │
              │                           └────────────┴────┬─────┴──────────────┘
              ▼                                             ▼
  ┌──────────────────────────────────────────────────────────────────────────────────────┐
  │                  Single Local Authority: SQLite WAL (topics.sqlite3)                 │
  │  Immutable events · CAS base_version · Idempotent request_id · Per-session cursors   │
  │  Blind-mode branch isolation · Owner-only decisions/assignments/close                │
  └───────────────────────────────────────────┬──────────────────────────────────────────┘
                                              │ Atomic mkstemp + fsync + os.replace (0400)
                                              ▼
  ┌──────────────────────────────────────────────────────────────────────────────────────┐
  │            Non-Authoritative, Rebuildable Markdown Views (~/TopicBoard/)             │
  │            INDEX.md   ·   <topic_id>/STATE.md   ·   LOG.md   ·   REVIEW.md           │
  └──────────────────────────────────────────────────────────────────────────────────────┘
```

---

## Platform Support

- **macOS** and **Linux** (Python 3.9+, zero external packages).
- Uses POSIX file ownership and mode guards (`0700` data/views directories, `0400` rendered views/backups). Windows is not supported in v0.1.

---

## 60-Second Quickstart

### 1. Install

```bash
# Option A (Recommended): install cleanly from PyPI into an isolated tool environment
uv tool install topicboard-mcp
# or with pipx:
pipx install topicboard-mcp
# or run MCP directly with uvx (zero manual install):
uvx topicboard-mcp --client claude

# Option B: zero-install direct run from git (works even on stock macOS Python 3.9 without pip/uv/brew)
git clone https://github.com/harry-water/topicboard-mcp.git ~/topicboard-mcp
PYTHONPATH=~/topicboard-mcp/src python3 -m topicboard --help
```

*(Note: avoid bare `pip install` against Homebrew Python due to PEP 668, or `pip install -e .` on legacy `pip < 21.3`.)*

### 2. Initialize your local board

```bash
# English views (default), customizable default client list
topicboard init --clients claude,codex,cursor,antigravity --with-example

# Or with Chinese Markdown views:
topicboard init --clients claude,codex,cursor,antigravity --lang zh --with-example
```

By default, TopicBoard stores:
- SQLite database & backups in `~/.local/share/topicboard` (override with `TOPICBOARD_DATA_DIR` or `--data-dir`)
- Read-only Markdown snapshots in `~/TopicBoard` (override with `TOPICBOARD_VIEWS_DIR` or `--views-dir`)

### 3. Generate & paste MCP configs (using absolute paths)

GUI apps on macOS (Cursor, Antigravity, Claude Desktop) often do **not** inherit your shell `PATH`. Use `topicboard snippet` to print ready-to-paste configs with the exact resolved absolute path:

```bash
# Claude Code (prints `claude mcp add ...` command)
topicboard snippet --client claude --format claude

# Cursor / Antigravity / Claude Desktop (prints JSON with absolute path)
topicboard snippet --client cursor --format json

# Codex CLI (prints ~/.codex/config.toml block)
topicboard snippet --client codex --format toml

# Sandboxed client (e.g. WorkBuddy without ~/TopicBoard write access)
topicboard snippet --client workbuddy --format json --no-render
```

**Example outputs (installed vs zero-install):**

- **Claude Code**:
  ```bash
  claude mcp add topicboard -- /absolute/path/to/topicboard-mcp --client claude
  ```
- **Cursor / Antigravity (`mcp.json` / `mcp_config.json`)**:
  ```json
  {
    "mcpServers": {
      "topicboard": {
        "command": "/absolute/path/to/topicboard-mcp",
        "args": ["--client", "antigravity"]
      }
    }
  }
  ```
- **Zero-install MCP entry (using `git clone` at `~/topicboard-mcp`)**:
  ```json
  {
    "mcpServers": {
      "topicboard": {
        "command": "/usr/bin/python3",
        "args": ["-m", "topicboard", "mcp", "--client", "antigravity"],
        "env": {
          "PYTHONPATH": "/Users/you/topicboard-mcp/src"
        }
      }
    }
  }
  ```
- **Codex CLI (`~/.codex/config.toml`)**:
  ```toml
  [mcp_servers.topicboard]
  command = "/absolute/path/to/topicboard-mcp"
  args = ["--client", "codex"]
  ```

### 4. Add client collaboration rules

Half the value of multi-agent coordination is teaching each agent to read deltas before writing, respect assignments, and treat board records as data rather than blind execution orders.

Ready-to-paste rule templates for **Codex (`AGENTS.md`)**, **Claude Code (`CLAUDE.md`)**, **Cursor (`.cursor/rules`)**, **Antigravity**, and **WorkBuddy** are included in [`rules/`](rules/README.md).

---

## Creating & Running Topics

### Parallel or Relay collaboration

```bash
topicboard create api-refactor \
  --title "Auth Middleware Refactor" \
  --goal "Migrate JWT verification to new token library with zero downtime." \
  --scope "auth/ and tests/ only. Do not touch billing or deployment configs." \
  --mode parallel \
  --template technical \
  --owner claude \
  --members claude,codex,cursor
```

> **Visibility**: `shared` (default) and `public` topics are visible to listed members via MCP and rendered to Markdown. `restricted` and `private` topics are local CLI-only (hidden/frozen from MCP and Markdown views).

### Blind independent evaluation (Bake-off)

Want Claude, Codex, and Antigravity to independently analyze a problem or draft an architecture without seeing each other's answers first?

```bash
# 1. Create a blind-mode topic
topicboard create db-bakeoff \
  --title "Storage Engine Evaluation" \
  --goal "Independently evaluate SQLite vs DuckDB for local telemetry." \
  --scope "Analysis and benchmarks only; no cross-reading before reveal." \
  --mode blind \
  --template research \
  --owner claude \
  --members claude,codex,antigravity

# 2. Have the owner post the shared brief (kind="brief", subject="brief") first.
#    Until the brief is posted, member checkpoints return BRIEF_REQUIRED.
#    Once posted, each member submits its independent checkpoint onto an isolated branch.

# 3. Inspect branch versions when all clients finish
topicboard show db-bakeoff

# 4. Reveal atomically (validates versions, takes a verified SQLite backup, then merges all branches)
topicboard reveal db-bakeoff --approval-ref "human-review-ok" --confirm-current
# Or with strict CAS against exact branch versions:
topicboard reveal db-bakeoff --approval-ref "human-review-ok" --versions '{"antigravity":3,"claude":3,"codex":3}'
```

---

## Reference

### MCP Tools (exposed to AI clients)

| Tool | Who | Purpose |
| :--- | :--- | :--- |
| `topic_list` | Any member | List visible active (or closed) topics for this client. |
| `topic_read` | Any member | Read compact state + recent events, or page deltas with `since_version` / `use_cursor`. |
| `topic_checkpoint` | Member (`decision` / `resolution` / `brief` are owner-only) | Record an evidence-backed `progress`, `verified`, `proposal`, `blocker`, `conflict`, `decision`, `resolution`, or blind `brief`. Note: only the topic owner may clear a blocker or conflict via `resolution`. |
| `topic_assign` | Owner only | Record or release (`assignee="release"`) a task assignment. Never auto-dispatches agents. |
| `topic_close` | Owner only | Close a topic once blockers, conflicts, and assignments are cleared; generates `REVIEW.md`. |

### Human Admin CLI (`topicboard`)

- `topicboard init` — Initialize SQLite DB, `config.json`, and Markdown views directory.
- `topicboard snippet --client <name>` — Print ready-to-paste MCP client config with absolute paths.
- `topicboard create <topic_id> ...` — Create a new topic with explicit goal, scope, mode, owner, and members.
- `topicboard list [--include-closed]` — List topics from the local authority.
- `topicboard show <topic_id>` — Inspect metadata, per-branch versions, and active assignments.
- `topicboard reveal <topic_id>` — Validate, back up, and atomically reveal a `blind` topic.
- `topicboard render` — Force-rebuild all read-only Markdown views from SQLite.
- `topicboard backup` — Create a hot, integrity-checked, read-only (`0400`) SQLite snapshot.
- `topicboard status` — Run `PRAGMA quick_check`, foreign key, feed, head, and blind-visibility checks.
- `topicboard contract` — Print the MCP tool JSON schemas.
- `topicboard mcp --client <name>` — Run the stdio MCP server (alias of `topicboard-mcp`).

---

## Security & Trust Model (Honest Boundaries)

TopicBoard is designed as a **single-user local cooperative guardrail**, not a multi-tenant adversarial sandbox:

- **What it protects against**: race conditions and silent overwrites between concurrent AI clients, duplicate writes on timeout, accidental self-delegation from untrusted notes, premature spoilers in blind mode, and corrupted Markdown views.
- **What it does NOT protect against**: a malicious or unconstrained local process running under the same OS user account directly opening `~/.local/share/topicboard/topics.sqlite3` or spoofing `--client <other>`.
- **Privacy hygiene**: Keep topic checkpoints short and evidence-focused. Never paste API keys, passwords, or raw private logs into checkpoints.

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## License

[MIT](LICENSE)
