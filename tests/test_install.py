import os
import subprocess
import sys

from support import CLI, FAST, ROOT, Base

class Install(Base):
    def test_rerun_is_noop(self):
        self.cr("install", "cursor", *FAST)
        out = self.cr("install", "cursor").stdout
        self.assertRegex(out, r"summary: ok \d+\n")

    def test_dry_run_writes_nothing(self):
        self.cr("install", "cursor,claude", write=False)
        self.assertEqual(list(self.t.iterdir()), [])

    def test_first_install_without_apply_writes_nothing(self):
        r = subprocess.run([sys.executable, str(CLI), "install", "cursor"], cwd=self.t,
                           env=dict(os.environ, AGENTRULES_HOME=str(self.home)),
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("-y", r.stdout)
        self.assertEqual(list(self.t.iterdir()), [])

    def test_cursor_only_layout(self):
        self.cr("install", "cursor", *FAST)
        for r in ("00-main", "10-dynamic-access", "20-coding", "30-frontend"):
            self.assertTrue((self.t / f".cursor/rules/{r}.mdc").is_file())
        self.assertFalse((self.t / "AGENTS.md").exists())
        self.assertTrue((self.t / ".agents/skills/antislop/SKILL.md").is_file())
        self.assertTrue((self.t / ".cbmignore").is_file() and (self.t / ".graphifyignore").is_file())

    def test_multi_agent_no_duplicate_rules(self):
        self.cr("install", "cursor,claude", *FAST)
        self.assertIn("callrules:begin", (self.t / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertFalse((self.t / ".cursor/rules/00-main.mdc").exists())
        self.assertEqual((self.t / "CLAUDE.md").read_text(encoding="utf-8"), "@AGENTS.md\n")
        self.assertTrue((self.t / ".claude/skills/antislop").is_symlink())

    def test_codex_gets_conditional_sections(self):
        self.cr("install", "codex", *FAST)
        txt = (self.t / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("# 20-coding (conditional): When reading or editing code files", txt)
        self.assertIn("[mcp_servers.codebase-memory-mcp]", (self.t / ".codex/config.toml").read_text(encoding="utf-8"))

    def test_no_symlink_to_repo(self):
        self.cr("install", "claude")
        for p in self.t.rglob("*"):
            if p.is_symlink():
                self.assertFalse(os.readlink(p).startswith(str(ROOT)), p)

    def test_description_override_applied(self):
        self.cr("install", "cursor", *FAST)
        head = (self.t / ".agents/skills/antislop-pixel/SKILL.md").read_text(encoding="utf-8").split("\n---", 1)[0]
        self.assertIn('description: "Reproduce a web UI 1:1', head)
