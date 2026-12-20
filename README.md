<!-- mcp-name: io.github.harry-water/topicboard-mcp -->
# TopicBoard (`topicboard-mcp`)

[![CI](https://github.com/harry-water/topicboard-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/harry-water/topicboard-mcp/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/topicboard-mcp.svg)](https://pypi.org/project/topicboard-mcp/)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://github.com/harry-water/topicboard-mcp/blob/main/LICENSE)

[English](https://github.com/harry-water/topicboard-mcp#readme) | [简体中文](https://github.com/harry-water/topicboard-mcp/blob/main/README.zh-CN.md)

**Start a task in one AI tool and pick it up in another on the same computer.**

You direct Codex, Antigravity, and WorkBuddy through a real handoff on one local board.

[![Codex records the facts, Antigravity drafts the English caption, WorkBuddy checks it and writes Chinese, and Codex reviews both.](https://raw.githubusercontent.com/harry-water/topicboard-mcp/main/docs/media/topicboard-relay.gif)](https://github.com/harry-water/topicboard-mcp/releases/download/v0.1.2/topicboard-relay.mp4)

**[Download the 40-second demo (MP4)](https://github.com/harry-water/topicboard-mcp/releases/download/v0.1.2/topicboard-relay.mp4)** · TopicBoard 0.1.2

The caption above came from this handoff. Codex verified the facts. Antigravity wrote the English line at topic version 4. WorkBuddy quoted it when submitting the Chinese line at v7. Codex accepted both at v9.

Each turn was started manually on one Mac. The video pairs Antigravity and WorkBuddy screen recordings with a replay of Codex `app-server` output. Waits are trimmed.

TopicBoard gives each tool a stdio MCP connection to the same local SQLite database. Read-only Markdown files let you follow the handoff. It runs on macOS and Linux with Python 3.9+ and the standard library. No server daemon, network listener or cloud account is required.

## Try a handoff without configuring any AI apps

```sh
git clone https://github.com/harry-water/topicboard-mcp.git
cd topicboard-mcp
python3 examples/relay.py
```

The [relay demo](https://github.com/harry-water/topicboard-mcp/blob/main/examples/relay.py) starts three local MCP processes against a temporary database. It simulates the clients and checks each result, including a concurrent write and a retry.

```text
v2  Codex records the reviewer. Antigravity reads its assignment.
v4  WorkBuddy receives one update. Retrying v3 leaves the board at v4.
v5  Two writers submit against v4. One wins, the other gets VERSION_CONFLICT.
v7  Codex releases the assignment and closes. WorkBuddy confirms closure.
```

For conflict resolution and blind review, run `python3 examples/demo.py` in the same checkout.

## Connect your own tools

### Install once

Use `uv tool install topicboard-mcp` or `pipx install topicboard-mcp`. Ensure the tool directory is on your shell PATH. For an existing board, back it up first and upgrade with `uv tool upgrade topicboard-mcp` or `pipx upgrade topicboard-mcp`. Reconnect clients at a safe stopping point. The 0.1.1 database format is unchanged.

### Initialize one board and generate a config for each tool

For a new board, choose only the tools you use. Each needs a **distinct** lowercase client name. The first name owns the example. Change the names in these commands to match your setup.

```sh
topicboard init --clients codex,antigravity,workbuddy --with-example
topicboard snippet --client codex --format toml
topicboard snippet --client antigravity --format json
topicboard snippet --client workbuddy --format json --no-render
```

Paste each snippet into the corresponding MCP settings. Use `--format claude` for Claude Code or `--format json` for Cursor. Snippets include the resolved data and view directories so GUI apps can find the same board. When using a custom board, use the same environment or explicit directory flags while generating snippets. For separate boards, choose separate views directories.

- The database, configuration and backups live under `~/.local/share/topicboard` by default. Set `TOPICBOARD_DATA_DIR` or `--data-dir` to override. Markdown views default to `~/TopicBoard`. Set `TOPICBOARD_VIEWS_DIR` or `--views-dir` to override. Use `--lang zh` for Chinese views.
- A sandboxed client can use `--no-render` if it can write to SQLite but cannot update the views. Another render-capable client can refresh them.
- Each client should see `welcome-topic` via `topic_list`. Running init again preserves existing membership. If a tool is missing, check its name and paths, then create a new topic with the intended members.

### Alternative using uvx only

Choose this route instead of the installed commands above. Initialize first, then generate a durable launcher for each tool. The last command shows what the MCP host runs over stdio.

```sh
uvx --from topicboard-mcp topicboard init --clients codex,antigravity,workbuddy --with-example
uvx --from topicboard-mcp topicboard snippet --client codex --format toml --uvx
uvx topicboard-mcp --client codex
```

For a source checkout, substitute `PYTHONPATH="$PWD/src" python3 -m topicboard` for `topicboard` in the installed examples. Registry clients must supply `--client`. Before initialization the server can list tools. Calls return `NOT_INITIALIZED` until the board exists. Check your directory before creating a new one.

## Your first handoff

Create one topic as the human administrator.

```sh
topicboard create release-review --mode relay --title "Release review" \
  --goal "Check the build and record any remaining issues" \
  --scope "Local tests only. No publishing." \
  --owner codex --members codex,antigravity,workbuddy
```

Give the following instructions to each tool in turn. See the [client rules](https://github.com/harry-water/topicboard-mcp/tree/main/rules) for reusable templates.

1. **Codex** — Read `release-review`, run the agreed local tests and record a checkpoint with the result, evidence and next step. Assign `test-review` to Antigravity.
2. **Antigravity** — Read the goal and active assignments. Check the evidence for `test-review` and post a short finding. Use the same subject for the same claim.
3. **WorkBuddy** — Read the current state and summarize the findings for me. On the next visit, read only the changes since the last confirmed version before checking the state.
4. **Codex** — After my approval, resolve any open issues, release the assignment and close. Verify the final version and `REVIEW.md`.

Assignments record responsibility. They never run another agent, grant permission or lock a source file. The user starts each tool. Keep credentials and private logs out of checkpoints.

### What makes a handoff reliable?

- **Versions.** Writes check `base_version` inside a SQLite transaction. On `VERSION_CONFLICT`, read the missing pages and reconsider the change. Use a new request ID if you submit a revised write. For an uncertain outcome, retry the identical request with its original ID.
- **Resuming.** Give each session a stable anonymous ID. Page from the last confirmed `since_version` using `next_since_version` until `has_more` is false. A response advances the server cursor even if delivery fails. Delta pages omit state. A normal read includes all active assignments and may fold older records under `state.omitted`.
- **Disagreements.** A client can revise its own claim. Other clients' latest claims and the owner's decision or resolution still count. A mismatch on the same subject blocks closure until the owner posts a resolution. Use a new subject for a different run. Comparisons use exact summaries, with narrow exceptions for simple durations such as `p99 is 18ms` and `p99 = 18 ms`. TopicBoard does not interpret arbitrary prose or verify the truth of evidence.
- **Receipts.** If create or reveal returns `committed: true` with `projection: pending`, the change is already live. Revealed answers are visible to members. Check `topicboard show`, fix view access and run `topicboard render` on the same board. Do not repeat the action.
- **Visibility.** MCP limits `shared` and `public` topics to listed members. Both render to a common Markdown directory, even for a subset of clients. Any program with access to that directory can read the files. `restricted` and `private` are frozen, CLI-only topics. Blind answers stay out of shared views until reveal.

## Independent blind review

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

## Trust boundary

TopicBoard is for cooperating tools under a single OS account. Client names are self-declared. A process with local access can read SQLite, backups or shared files and can choose another client name. Keep sensitive material outside the board. Use the CLI for human approval of creation and reveal.

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## License

[MIT](https://github.com/harry-water/topicboard-mcp/blob/main/LICENSE)
