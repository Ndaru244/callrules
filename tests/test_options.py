import json

from support import FAST, FE, Base

class Options(Base):
    def test_remote_mcp_with_all_and_generic(self):
        import tomllib
        self.cr("install", "all", "-w", "context7", *FAST, write=False)
        self.assertEqual(list(self.t.iterdir()), [])
        self.cr("install", "all", "-w", "context7", *FAST)
        for rel, key in ((".cursor/mcp.json", "mcpServers"), (".mcp.json", "mcpServers"),
                         (".agents/mcp_config.json", "mcpServers"), (".gemini/settings.json", "mcpServers"),
                         (".vscode/mcp.json", "servers")):
            self.assertIn("context7", json.loads((self.t / rel).read_text(encoding="utf-8"))[key])
        cfg = tomllib.loads((self.t / ".codex/config.toml").read_text(encoding="utf-8"))
        self.assertIn("context7", cfg["mcp_servers"])
        self.cr("install", "generic")
        self.assertTrue((self.t / "AGENTS.md").is_file())
        self.assertFalse(any("mcp" in info for info in self.lock()["files"].values()))

    def test_without_is_remembered_and_resettable(self):
        self.cr("install", "cursor", *FE, "-x", "design-taste-frontend,playwright")
        self.assertFalse((self.t / ".agents/skills/design-taste-frontend").exists())
        self.assertNotIn("playwright", json.loads((self.t / ".cursor/mcp.json").read_text(encoding="utf-8"))["mcpServers"])
        self.cr("install", "cursor")
        self.assertFalse((self.t / ".agents/skills/design-taste-frontend").exists())
        self.assertEqual(self.lock()["without"], ["design-taste-frontend", "playwright"])
        self.cr("install", "cursor", "-x", "none")
        self.assertTrue((self.t / ".agents/skills/design-taste-frontend/SKILL.md").is_file())

    def test_without_removes_previously_installed_skill(self):
        self.cr("install", "cursor")
        self.cr("install", "-x", "design-taste-frontend")
        self.assertFalse((self.t / ".agents/skills/design-taste-frontend").exists())

    def test_with_optional_skill(self):
        self.cr("install", "cursor", "-w", "ponytail", *FAST)
        self.assertTrue((self.t / ".agents/skills/ponytail/SKILL.md").is_file())

    def test_unknown_names_die(self):
        self.assertNotEqual(self.cr("install", "cursor", "-x", "nope", ok=False).returncode, 0)
        self.assertNotEqual(self.cr("install", "nope", ok=False).returncode, 0)

    def test_typos_and_old_syntax_exit_2_with_a_hint(self):
        for args, hint in ((("install", "curser"), "did you mean cursor?"), (("instal",), "did you mean install?"),
                           (("-a", "cursor", "--apply"), "callrules install <agent>"), (("build",), "callrules kit build")):
            r = self.cr(*args, ok=False)
            self.assertEqual(r.returncode, 2, args)
            self.assertIn(hint, r.stderr)
        self.assertEqual(list(self.t.iterdir()), [])

    def test_missing_agent_lists_ready_commands(self):
        r = self.cr("install", ok=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("callrules install cursor frontend-template -y", r.stderr)
        self.assertIn("Next", self.cr().stdout)

    def test_no_mcp(self):
        self.cr("install", "cursor", "--no-mcp", *FAST)
        self.assertFalse((self.t / ".cursor/mcp.json").exists())
