"""Exercise the user-facing 0.1.3 workflows against disposable boards."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

from topicboard.policy import KINDS, Problem
from topicboard.storage import Store


class UserFlows(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.umask, os.umask(0o077))
        self.home = Path(tmp.name).resolve()
        self.env = dict(HOME=str(self.home), PYTHONPATH=str(SRC), PYTHONUTF8="1",
                        PATH=os.defpath, TOPICBOARD_DATA_DIR=str(self.home / "board"))
        self.cli("init", "--lang", "zh", "--clients", "spark,codex,antigravity")
        self.db = Store(self.home / "board", self.home / "TopicBoard", lang="zh")
        self.addCleanup(self.db.close)
        self.create("handoff")
        self.base = dict(topic_id="handoff", session_id="s", summary="private prose", evidence="ok")
        self.assignment = dict(self.base, subject="install-test", assignee="codex",
                               base_version=1, request_id="assign")

    def create(self, topic, mode="relay", visibility="shared"):
        self.db.create(topic, "FAQ", "Goal", "Scope", "writing", mode, visibility, "spark",
                       "Start", "Plan", "Draft", ["spark", "codex"])

    def cli(self, *args, code=0):
        r = subprocess.run([sys.executable, "-B", "-m", "topicboard", *args],
                           cwd=self.home, env=self.env, capture_output=True, text=True, timeout=15)
        self.assertEqual(r.returncode, code, (r.stdout, r.stderr))
        self.assertNotIn("Traceback", r.stderr)
        return r.stdout or r.stderr

    def rejected(self, client, tool, args):
        with self.assertRaises(Problem) as caught:
            self.db.call(client, tool, args)
        return caught.exception.body

    def test_actionable_errors_and_release(self):
        args = dict(self.base, subject="install-test", kind="review", base_version=1,
                    request_id="review", next_step="Review")
        error = self.rejected("spark", "topic_checkpoint", args)
        self.assertEqual(error["error"], "BAD_VALUE")
        self.assertEqual(error["field"], "kind")
        self.assertEqual(error["allowed"], list(KINDS))
        self.assertIn("verified", error["hint"])
        self.assertNotIn("private prose", str(error))
        self.db.call("spark", "topic_assign", self.assignment)
        args.update(kind="verified")
        error = self.rejected("codex", "topic_checkpoint", args)
        self.assertEqual((error["error"], error["version"]), ("VERSION_CONFLICT", 2))
        args.update(base_version=2, request_id="corrected")
        self.db.call("codex", "topic_checkpoint", args)
        closure = dict(self.base, base_version=3, request_id="close")
        self.assertNotIn("assignments", self.rejected("codex", "topic_close", closure))
        error = self.rejected("spark", "topic_close", closure)
        self.assertEqual(error["error"], "ACTIVE_ASSIGNMENTS")
        self.assertEqual(error["assignments"], {"install-test": "codex"})
        self.assertIn("assignee='release'", error["hint"])
        self.db.call("spark", "topic_assign", dict(self.assignment, assignee="release",
                                                 base_version=3, request_id="release"))
        self.db.call("spark", "topic_close", dict(closure, base_version=4, request_id="final"))
        self.assertIn("CLOSED", self.cli("handoff", "handoff", "--to", "codex", code=2))

    def test_handoff_has_no_side_effects(self):
        self.db.call("spark", "topic_assign", self.assignment, can_render=False)
        start = self.db.c.total_changes
        req = dict(topic_id="handoff", to="codex")
        answer = self.db.call("spark", "topic_handoff", req)
        self.assertEqual(self.db.c.total_changes, start)
        self.assertEqual(answer["version"], 2)
        self.assertEqual(answer["assignments"], ["install-test"])
        self.assertNotIn("private prose", answer["prompt"])
        self.assertIn("state.assignments", answer["prompt"])
        self.assertIn("自己的上次确认版本", answer["prompt"])
        self.assertFalse((self.home / "TopicBoard/handoff/STATE.md").exists())
        plain = self.cli("handoff", "handoff", "--to", "codex")
        self.assertEqual(plain.strip(), answer["prompt"])
        self.assertIn("last confirmed", self.cli("handoff", "handoff", "--to", "codex", "--lang", "en"))
        self.db.call("spark", "topic_assign", dict(self.assignment, assignee="release",
                                                 base_version=2, request_id="release"))
        updated = json.loads(self.cli("handoff", "handoff", "--to", "codex", "--json"))
        self.assertEqual((updated["version"], updated["assignments"]), (3, []))
        self.assertNotIn("install-test", updated["prompt"])

    def test_only_members_and_shareable_topics(self):
        req = dict(topic_id="handoff", to="codex")
        for client, to in [("outsider", "codex"), ("spark", "outsider")]:
            e = self.rejected(client, "topic_handoff", dict(req, to=to))
            self.assertEqual(e["error"], "NOT_FOUND")
            self.assertNotIn("assignments", e)
        for mode, visibility, expected in [("blind", "shared", "BLIND_LOCKED"),
                                           ("relay", "private", "NOT_FOUND"),
                                           ("relay", "restricted", "NOT_FOUND")]:
            self.create(visibility, mode, visibility)
            e = self.rejected("spark", "topic_handoff", dict(req, topic_id=visibility))
            self.assertEqual(e["error"], expected)
            self.assertIn(expected, self.cli("handoff", visibility, "--to", "codex", code=2))
            self.assertIn(expected, self.cli("export", visibility, "-o", "blocked.md", code=2))
            self.assertFalse((self.home / "blocked.md").exists())

    def test_single_file_uses_database_not_stale_view(self):
        self.db.call("spark", "topic_assign", self.assignment, can_render=False)
        text = self.cli("export", "handoff")
        self.assertIn("install-test", text)
        self.assertIn("private prose", text)
        self.assertIn("## v2", text)
        self.assertNotIn("](LOG.md)", text)
        self.assertNotIn("](STATE.md)", text)
        self.cli("export", "handoff", "-o", "out.md")
        out = self.home / "out.md"
        self.assertEqual(out.read_text(encoding="utf-8"), text)
        self.assertEqual(out.stat().st_mode & 0o777, 0o600)
        out.write_text("keep")
        self.assertIn("OUTPUT_EXISTS", self.cli("export", "handoff", "-o", "out.md", code=2))
        self.assertEqual(out.read_text(), "keep")

    def test_doctor_configuration_and_membership(self):
        file = self.home / "app.json"
        args = ["doctor", "--topic", "handoff", "--config"]
        def check_config(who, change=None, code=0):
            data = json.loads(self.cli("snippet", "--client", who, "--no-render"))
            entry = data["mcpServers"]["topicboard"]
            entry["env"] = {"PRIVATE_SETTING": "never-echo"}
            if change:
                flag, value = change
                entry["args"][entry["args"].index(flag) + 1] = value
            file.write_text(json.dumps(data))
            res = self.cli(*args, who+"="+str(file), code=code)
            self.assertNotIn("never-echo", res)
            return json.loads(res)["config_checks"][0]
        self.assertTrue(check_config("codex")["no_render"])
        for flag, value, error in [("--client", "wrong", "CLIENT_MISMATCH"),
                                   ("--data-dir", "/wrong", "DATA_DIR_MISMATCH"),
                                   ("--views-dir", "/wrong", "VIEWS_DIR_MISMATCH")]:
            self.assertEqual(check_config("codex", (flag, value), 2)["error"], error)
        self.assertEqual(check_config("antigravity", code=2)["error"], "NOT_A_MEMBER")
        file.write_text("never-echo")
        self.assertNotIn("never-echo", self.cli(*args, "codex="+str(file), code=2))

    def test_doctor_static_only(self):
        base = json.loads(self.cli("doctor"))
        self.assertEqual(base["live_connection"], "not_tested")
        self.assertEqual(base["config_checks"], [])
        self.assertIn("RENDER_PENDING", base["warnings"])
        codex = self.home / ".codex/config.toml"
        codex.parent.mkdir()
        codex.write_text(self.cli("snippet", "--client", "codex", "--format", "toml"))
        checks = json.loads(self.cli("doctor", "--local", code=2))["config_checks"]
        rows = {r["client"]:r for r in checks}
        self.assertEqual(rows["antigravity"]["error"], "CONFIG_UNREADABLE")
        if sys.version_info >= (3, 11):
            self.assertTrue(rows["codex"]["ok"], rows)
        else:
            self.assertEqual(rows["codex"]["error"], "TOML_NEEDS_PYTHON_311")

if __name__ == "__main__":
    unittest.main()
