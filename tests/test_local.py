import json, os, subprocess, sys

from support import FAST, Scratch

class LocalOverride(Scratch):

    def test_checkout_is_detected_through_cli_symlink(self):
        (self.home / "local.toml").write_text(
            '[defaults]\nagents = ["codex"]\n[setup]\nskills = ["systematic-debugging"]\n',
            encoding="utf-8",
        )
        launcher = self.t / "callrules"
        launcher.symlink_to(self.home / "bin/callrules")
        env = os.environ.copy()
        env.pop("AGENTRULES_HOME", None)
        result = subprocess.run([sys.executable, str(launcher), "--no-mcp", "--apply"], cwd=self.t,
                                env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.lock()["agents"], ["codex"])
        self.assertTrue((self.t / ".agents/skills/systematic-debugging/SKILL.md").is_file())

    def test_local_toml_replaces_lists_and_merges_tables(self):
        (self.home / "local.toml").write_text(encoding="utf-8", newline="\n", data=
            '[defaults]\nagents = ["claude"]\n'
            '[setup]\nskills = ["systematic-debugging"]\nmcp = ["codebase-memory-mcp"]\n'
            '[mcp.codebase-memory-mcp]\ncommand = "/opt/cbm"\n')
        self.cr()
        self.assertEqual(sorted(p.name for p in (self.t / ".claude/skills").iterdir()), ["systematic-debugging"])
        servers = json.loads((self.t / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        self.assertEqual(servers, {"codebase-memory-mcp": {"command": "/opt/cbm", "args": []}})
        doc = self.cr("doctor", cwd=self.home).stdout
        self.assertIn("local.toml active", doc)
        self.assertIn("not installed", doc)

    def test_user_profile_rendered(self):
        (self.home / "local.toml").write_text(encoding="utf-8", newline="\n", data=
            '[user]\nname = "Ndaru"\nlanguage = "Indonesian"\nprivate_paths = ["finance/", ".vault/"]\n')
        self.cr("-a", "cursor", *FAST)
        main = (self.t / ".cursor/rules/00-main.mdc").read_text(encoding="utf-8")
        self.assertIn("Respond in Indonesian.", main)
        self.assertIn("unless Ndaru asks", main)
        self.assertIn("private keys, `finance/`, `.vault/`.", (self.t / ".cursor/rules/10-dynamic-access.mdc").read_text(encoding="utf-8"))
        self.assertIn("finance/\n.vault/\n", (self.t / ".cbmignore").read_text(encoding="utf-8"))
        self.assertIn("- Ndaru says", (self.t / ".agents/skills/systematic-debugging/SKILL.md").read_text(encoding="utf-8"))

    def test_generic_profile_by_default(self):
        self.cr("-a", "cursor", *FAST)
        main = (self.t / ".cursor/rules/00-main.mdc").read_text(encoding="utf-8")
        self.assertIn("Respond in the language the user writes in.", main)
        self.assertNotIn("{{", main + (self.t / ".cbmignore").read_text(encoding="utf-8"))
