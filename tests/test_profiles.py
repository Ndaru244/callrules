import json

from support import FE, Scratch


class Profiles(Scratch):
    def write(self, rel, text):
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def test_default_profile_has_only_the_core(self):
        self.cr("install", "cursor")
        self.assertEqual(self.lock()["profile"], "default")
        self.assertEqual(self.lock()["version"], 3)
        self.assertTrue((self.t / ".cursor/rules/20-coding.mdc").is_file())
        self.assertFalse((self.t / ".cursor/rules/30-frontend.mdc").exists())
        self.assertFalse((self.t / ".agents/skills/antislop").exists())
        self.assertEqual(list(json.loads((self.t / ".cursor/mcp.json").read_text(encoding="utf-8"))["mcpServers"]), ["codebase-memory-mcp"])

    def test_profile_is_remembered_and_switch_removes_unedited_files(self):
        self.cr("install", "cursor", *FE, "-x", "design-taste-frontend")
        self.assertTrue((self.t / ".cursor/rules/30-frontend.mdc").is_file())
        self.cr("migrate", "-y")
        self.assertEqual(self.lock()["profile"], "frontend-template")
        (self.t / ".agents/skills/antislop/SKILL.md").write_text("mine\n", encoding="utf-8")
        self.cr("install", "cursor", "default")
        self.assertFalse((self.t / ".cursor/rules/30-frontend.mdc").exists())
        self.assertFalse((self.t / ".agents/skills/antislop-ui").exists())
        self.assertEqual((self.t / ".agents/skills/antislop/SKILL.md").read_text(encoding="utf-8"), "mine\n")
        self.assertEqual(self.lock()["profile"], "default")

    def test_lock_from_0_3_reads_as_frontend_template(self):
        self.cr("install", "cursor", *FE, "-x", "design-taste-frontend")
        lock = self.lock()
        lock.pop("profile")
        lock["version"] = 2
        (self.t / ".callrules.lock").write_text(json.dumps(lock), encoding="utf-8")
        self.assertIn("profile=frontend-template", self.cr("status").stdout)
        out = self.cr("migrate", "-y").stdout
        self.assertNotIn("  - ", out)
        self.assertEqual(self.lock()["profile"], "frontend-template")

    def test_unknown_profile_lists_the_valid_ones(self):
        r = self.cr("install", "cursor", "nope", ok=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("default, backend-template, frontend-template", r.stderr)

    def test_extends_overlay_and_label(self):
        self.write("templates/profiles/web-api/profile.toml", 'extends = ["frontend-template"]\ndrop = ["playwright"]\n')
        self.write("local/profiles/web-api/profile.toml", 'mcp = ["context7"]\n')
        self.write("local/profiles/default/profile.toml", 'drop = ["git-commit"]\n')
        show = json.loads(self.cr("profile", "show", "web-api", "--json", cwd=self.home).stdout)
        self.assertEqual(show["label"], "Web API")
        self.assertEqual(show["extends"], ["default", "frontend-template"])
        self.assertIn("30-frontend", show["rules"])
        self.assertNotIn("git-commit", show["skills"])
        self.assertEqual(show["mcp"], ["codebase-memory-mcp", "context7"])

    def test_doctor_reports_bad_profiles(self):
        self.write("templates/profiles/a/profile.toml", 'extends = ["b"]\n')
        self.write("templates/profiles/b/profile.toml", 'extends = ["a"]\ndrop = ["00-main"]\nskills = ["nope"]\nmode = 1\n')
        self.write("templates/profiles/claude/profile.toml", "")
        out = self.cr("doctor", cwd=self.home, ok=False).stdout
        for msg in ("extends cycle", "00-main cannot be dropped", "skill nope is not registered", "unknown key mode", "not an agent name"):
            self.assertIn(msg, out)

    def test_cloud_mcp_in_profile_needs_with(self):
        self.write("templates/profiles/backend-template/profile.toml", 'mcp = ["context7"]\n')
        r = self.cr("install", "cursor", "backend-template")
        self.assertIn("cloud MCP context7 in the profile skipped", r.stdout)
        servers = lambda: json.loads((self.t / ".cursor/mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        self.assertNotIn("context7", servers())
        self.cr("install", "cursor", "-w", "context7")
        self.assertIn("context7", servers())

    def test_build_writes_one_kit_per_profile(self):
        self.cr("kit", "build", "all", "-y", cwd=self.home)
        for p in ("default", "backend-template", "frontend-template"):
            self.assertEqual(json.loads((self.home / f"kits/{p}/claude/files/.callrules.lock").read_text(encoding="utf-8"))["profile"], p)
        self.assertIn("install cursor frontend-template -y", (self.home / "kits/frontend-template/cursor/README.md").read_text(encoding="utf-8"))
        self.assertFalse((self.home / "kits/default/cursor/files/.agents/skills/antislop").exists())
