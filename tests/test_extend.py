import os
from unittest import mock

from support import FAST, Scratch

RULE = "---\ndescription: {0}\n{1}\n---\n\n# Mine\n\n- {0} marker.\n"


class Extend(Scratch):
    """The user's own rules and skills next to the defaults."""

    def add_rules(self):
        d = self.home / "local/rules"
        d.mkdir(parents=True)
        (d / "90-style.mdc").write_text(RULE.format("Long answers", "alwaysApply: true"), encoding="utf-8")
        (d / "35-api.mdc").write_text(RULE.format("API handlers", "globs: **/api/**\nalwaysApply: false"), encoding="utf-8")
        overlay = self.home / "local/profiles/default"
        overlay.mkdir(parents=True)
        (overlay / "profile.toml").write_text('rules = ["90-style", "35-api"]\n', encoding="utf-8")

    def install(self, agent):
        project = self.t / agent
        project.mkdir()
        self.cr("install", agent, "-C", str(project), "--no-mcp", *FAST)
        return project

    def test_user_rules_are_named_after_the_defaults_in_agents_md(self):
        self.add_rules()
        for agent in ("claude", "codex", "gemini", "antigravity", "copilot", "generic"):
            with self.subTest(agent=agent):
                text = (self.install(agent) / "AGENTS.md").read_text(encoding="utf-8")
                defaults, _, own = text.partition("\n## User rules\n")
                self.assertIn("# Precedence", defaults)
                self.assertNotIn("Long answers marker", defaults)
                self.assertIn("### 90-style: Long answers", own)
                self.assertIn("#### Mine", own)
                if agent in ("codex", "gemini", "generic"):
                    self.assertIn("Only for files matching `**/api/**`", own)
                else:
                    self.assertNotIn("API handlers marker", text)

    def test_user_rules_keep_their_own_files_in_cursor(self):
        self.add_rules()
        project = self.install("cursor")
        self.assertTrue((project / ".cursor/rules/90-style.mdc").is_file())
        self.assertFalse((project / "AGENTS.md").exists())

    def test_no_user_section_without_user_rules(self):
        self.assertNotIn("\n## User rules\n", (self.install("codex") / "AGENTS.md").read_text(encoding="utf-8"))

    def test_project_skill_with_the_same_name_gets_no_files(self):
        for agent, base in (("cursor", ".agents"), ("claude", ".claude"), ("codex", ".agents")):
            with self.subTest(agent=agent):
                project = self.t / agent
                mine = project / base / "skills/systematic-debugging"
                mine.mkdir(parents=True)
                (mine / "SKILL.md").write_text("my own skill\n", encoding="utf-8")
                for _ in range(2):
                    r = self.cr("install", agent, "-C", str(project), "--no-mcp", *FAST)
                    self.assertIn("your own skill", r.stdout)
                self.cr("uninstall", "-C", str(project), "-y")
                self.assertEqual([p.name for p in mine.iterdir()], ["SKILL.md"])
                self.assertEqual((mine / "SKILL.md").read_text(encoding="utf-8"), "my own skill\n")

    def test_edited_installed_skill_still_updates_the_rest(self):
        self.cr("install", "cursor", "--no-mcp", *FAST)
        skill = self.t / ".agents/skills/systematic-debugging"
        (skill / "SKILL.md").write_text("edited\n", encoding="utf-8")
        (skill / "find-polluter.sh").unlink()
        self.cr("migrate", "-y")
        self.assertTrue((skill / "find-polluter.sh").is_file())

    def test_local_rule_with_a_default_name_is_reported(self):
        d = self.home / "local/rules"
        d.mkdir(parents=True)
        (d / "20-coding.mdc").write_text(RULE.format("Mine", "alwaysApply: true"), encoding="utf-8")
        self.assertIn("same name as a default rule", self.cr("doctor", cwd=self.home).stdout)

    def test_missing_mcp_command_is_reported(self):
        (self.home / "local.toml").write_text('[mcp.codebase-memory-mcp]\ncommand = "callrules-no-such-binary"\n', encoding="utf-8")
        r = self.cr("install", "cursor", *FAST)
        self.assertIn("'callrules-no-such-binary' not found", r.stdout)

    def test_mcp_server_file_in_templates_is_installed(self):
        (self.home / "templates/default/mcp/codebase-memory-mcp.toml").write_text('command = "/opt/from-template"\n', encoding="utf-8")
        self.cr("install", "claude", *FAST)
        self.assertIn("/opt/from-template", (self.t / ".mcp.json").read_text(encoding="utf-8"))

    def test_mcp_server_defined_twice_is_refused(self):
        with open(self.home / "manifest.toml", "a", encoding="utf-8") as f:
            f.write('\n[mcp.playwright]\ncommand = "npx"\n')
        r = self.cr("install", "cursor", *FAST, ok=False)
        self.assertIn("defined twice", r.stderr)

    def test_output_survives_a_narrow_console_encoding(self):
        # Windows pipes default to cp1252, which cannot print every character a diff may hold
        self.cr("install", "cursor", "--no-mcp", *FAST)
        rule = self.home / "templates/default/rules/20-coding.mdc"
        rule.write_text(rule.read_text(encoding="utf-8") + "- a \u2192 b\n", encoding="utf-8")
        with mock.patch.dict(os.environ, PYTHONIOENCODING="cp1252"):
            r = self.cr("migrate")
        self.assertIn("+- a ? b", r.stdout)
