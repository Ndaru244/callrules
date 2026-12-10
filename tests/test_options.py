import json

from support import FAST, Base

class Options(Base):
    def test_remote_mcp_with_all_and_generic(self):
        import tomllib
        self.cr("-a", "all", "-w", "context7", "-n", *FAST)
        self.assertEqual(list(self.t.iterdir()), [])
        self.cr("-a", "all", "-w", "context7", *FAST)
        for rel, key in ((".cursor/mcp.json", "mcpServers"), (".mcp.json", "mcpServers"),
                         (".agents/mcp_config.json", "mcpServers"), (".gemini/settings.json", "mcpServers"),
                         (".vscode/mcp.json", "servers")):
            self.assertIn("context7", json.loads((self.t / rel).read_text(encoding="utf-8"))[key])
        cfg = tomllib.loads((self.t / ".codex/config.toml").read_text(encoding="utf-8"))
        self.assertIn("context7", cfg["mcp_servers"])
        self.cr("migrate", "--apply", "-a", "generic")
        self.assertTrue((self.t / "AGENTS.md").is_file())
        self.assertFalse(any("mcp" in info for info in self.lock()["files"].values()))

    def test_without_is_remembered_and_resettable(self):
        self.cr("-a", "cursor", "-x", "design-taste-frontend,playwright")
        self.assertFalse((self.t / ".agents/skills/design-taste-frontend").exists())
        self.assertNotIn("playwright", json.loads((self.t / ".cursor/mcp.json").read_text(encoding="utf-8"))["mcpServers"])
        self.cr("-a", "cursor")
        self.assertFalse((self.t / ".agents/skills/design-taste-frontend").exists())
        self.assertEqual(self.lock()["without"], ["design-taste-frontend", "playwright"])
        self.cr("-a", "cursor", "-x", "none")
        self.assertTrue((self.t / ".agents/skills/design-taste-frontend/SKILL.md").is_file())

    def test_without_removes_previously_installed_skill(self):
        self.cr("-a", "cursor")
        self.cr("migrate", "--apply", "-x", "design-taste-frontend")
        self.assertFalse((self.t / ".agents/skills/design-taste-frontend").exists())

    def test_with_optional_skill(self):
        self.cr("-a", "cursor", "-w", "ponytail", *FAST)
        self.assertTrue((self.t / ".agents/skills/ponytail/SKILL.md").is_file())

    def test_unknown_names_die(self):
        self.assertNotEqual(self.cr("-a", "cursor", "-x", "nope", ok=False).returncode, 0)
        self.assertNotEqual(self.cr("-a", "nope", ok=False).returncode, 0)

    def test_agent_name_as_dir_dies(self):
        r = self.cr("cursor", "-n", ok=False)
        self.assertIn("-a cursor", r.stderr)
        self.assertFalse((self.t / "cursor").exists())
        (self.t / "cursor").mkdir()
        r = self.cr("cursor", ok=False)
        self.assertIn("-a cursor", r.stderr)
        self.assertEqual(list((self.t / "cursor").iterdir()), [])

    def test_no_mcp(self):
        self.cr("-a", "cursor", "--no-mcp", *FAST)
        self.assertFalse((self.t / ".cursor/mcp.json").exists())
