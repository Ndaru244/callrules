import hashlib, json, os, unittest
from pathlib import Path

from support import FAST, FE, ROOT, Base, sha

class Safety(Base):
    def test_shared_skills_become_copies_for_claude_only(self):
        self.cr("install", "cursor,claude", *FAST)
        skill = self.t / ".claude/skills/systematic-debugging"
        contents = {p.relative_to(skill): p.read_bytes() for p in skill.rglob("*") if p.is_file()}
        lock_before = (self.t / ".callrules.lock").read_bytes()
        self.cr("install", "claude", write=False)
        self.assertTrue(skill.is_symlink())
        self.assertEqual((self.t / ".callrules.lock").read_bytes(), lock_before)
        self.assertEqual((skill / "SKILL.md").read_bytes(), contents[Path("SKILL.md")])
        self.cr("install", "claude")
        self.assertTrue(skill.is_dir())
        self.assertFalse(skill.is_symlink())
        for rel, data in contents.items():
            self.assertEqual((skill / rel).read_bytes(), data)
        self.assertFalse((self.t / ".agents/skills").exists())
        self.assertRegex(self.cr("install", "claude").stdout, r"summary: ok \d+\n")

    def test_claude_transition_keeps_user_retargeted_skill_link(self):
        self.cr("install", "cursor,claude", *FAST)
        own = self.t / "own-skill"
        own.mkdir()
        (own / "SKILL.md").write_text("user skill\n", encoding="utf-8")
        skill = self.t / ".claude/skills/systematic-debugging"
        skill.unlink()
        skill.symlink_to(own, target_is_directory=True)
        self.cr("install", "claude")
        self.assertTrue(skill.is_symlink())
        self.assertEqual(skill.resolve(), own.resolve())
        self.assertEqual((own / "SKILL.md").read_text(encoding="utf-8"), "user skill\n")
        self.assertEqual(sorted(p.name for p in own.iterdir()), ["SKILL.md"])

    def test_cleanup_keeps_user_directory_symlink(self):
        self.cr("install", "cursor", *FAST)
        own = self.t / "personal"
        own.mkdir()
        (own / "keep.txt").write_text("keep\n", encoding="utf-8")
        link = self.t / ".cursor/personal"
        link.symlink_to(own, target_is_directory=True)
        self.cr("install", "claude", write=False)
        self.assertTrue(link.is_symlink())
        self.cr("install", "claude")
        self.assertTrue(link.is_symlink())
        self.assertEqual((link / "keep.txt").read_text(encoding="utf-8"), "keep\n")
        self.assertFalse((self.t / ".cursor/rules").exists())

    def test_cleanup_keeps_user_empty_directory(self):
        self.cr("install", "cursor", *FAST)
        own = self.t / ".cursor/personal"
        own.mkdir()
        self.cr("install", "claude")
        self.assertTrue(own.is_dir())
        self.assertFalse((self.t / ".cursor/rules").exists())

    def test_edited_file_never_overwritten(self):
        self.cr("install", "cursor", *FAST)
        f = self.t / ".cursor/rules/00-main.mdc"
        f.write_text(encoding="utf-8", newline="\n", data=f.read_text(encoding="utf-8") + "\n# mine\n")
        self.cr("migrate", "-y")
        self.assertTrue(f.read_text(encoding="utf-8").endswith("# mine\n"))
        self.assertIn("edited", self.cr("status").stdout)

    def test_migrate_updates_unedited_outdated_file(self):
        self.cr("install", "cursor", *FAST)
        f = self.t / ".cursor/rules/20-coding.mdc"
        want = f.read_text(encoding="utf-8")
        f.write_text(encoding="utf-8", newline="\n", data="old version\n")
        lk = self.lock()
        lk["files"][".cursor/rules/20-coding.mdc"]["sha"] = sha(f)
        (self.t / ".callrules.lock").write_text(encoding="utf-8", newline="\n", data=json.dumps(lk))
        self.assertIn("update available", self.cr("install", "cursor").stdout)
        self.assertEqual(f.read_text(encoding="utf-8"), "old version\n")
        self.cr("migrate", "-y")
        self.assertEqual(f.read_text(encoding="utf-8"), want)

    def test_migrate_dry_run_shows_text_diff(self):
        self.cr("install", "cursor", *FAST)
        f = self.t / ".cursor/rules/20-coding.mdc"
        want = f.read_text(encoding="utf-8")
        f.write_text(encoding="utf-8", newline="\n", data="old version\n")
        lk = self.lock()
        lk["files"][".cursor/rules/20-coding.mdc"]["sha"] = sha(f)
        (self.t / ".callrules.lock").write_text(encoding="utf-8", newline="\n", data=json.dumps(lk))
        out = self.cr("migrate").stdout
        self.assertIn("--- a/.cursor/rules/20-coding.mdc", out)
        self.assertIn("-old version", out)
        self.assertIn("+---", out)
        self.assertEqual(f.read_text(encoding="utf-8"), "old version\n")
        self.cr("migrate", "-y")
        self.assertEqual(f.read_text(encoding="utf-8"), want)

    def test_switch_agents_removes_only_unedited(self):
        self.cr("install", "cursor", *FAST)
        (self.t / ".cursor/rules/10-dynamic-access.mdc").write_text(encoding="utf-8", newline="\n", data="edited\n")
        out = self.cr("install", "cursor,claude").stdout
        self.assertFalse((self.t / ".cursor/rules/00-main.mdc").exists())
        self.assertTrue((self.t / ".cursor/rules/10-dynamic-access.mdc").exists())
        self.assertIn("edited (kept)", out)

    def test_existing_mcp_entries_kept(self):
        (self.t / ".cursor").mkdir()
        (self.t / ".cursor/mcp.json").write_text(encoding="utf-8", newline="\n", data=json.dumps({"mcpServers": {"mine": {"command": "x"}}}))
        self.cr("install", "cursor", *FAST)
        servers = json.loads((self.t / ".cursor/mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        self.assertIn("mine", servers)
        self.assertIn("codebase-memory-mcp", servers)

    def test_invalid_json_untouched(self):
        (self.t / ".cursor").mkdir()
        (self.t / ".cursor/mcp.json").write_text(encoding="utf-8", newline="\n", data="{ // comment\n}")
        out = self.cr("install", "cursor", *FAST).stdout
        self.assertIn("invalid JSON", out)
        self.assertEqual((self.t / ".cursor/mcp.json").read_text(encoding="utf-8"), "{ // comment\n}")

    def test_user_agents_md_untouched(self):
        (self.t / "AGENTS.md").write_text(encoding="utf-8", newline="\n", data="# my project\n")
        self.cr("install", "cursor,claude", *FAST)
        self.assertEqual((self.t / "AGENTS.md").read_text(encoding="utf-8"), "# my project\n")
        self.assertTrue((self.t / ".cursor/rules/00-main.mdc").is_file())

    def test_existing_user_file_skipped(self):
        (self.t / ".cbmignore").write_text(encoding="utf-8", newline="\n", data="mine\n")
        self.cr("install", "cursor", *FAST)
        self.assertEqual((self.t / ".cbmignore").read_text(encoding="utf-8"), "mine\n")

    def test_old_repo_symlink_replaced_by_copy(self):
        (self.t / ".agents/skills").mkdir(parents=True)
        src = ROOT / "templates/profiles/frontend-template/skills/vendor/taste-skill/design-taste-frontend"
        os.symlink(src, self.t / ".agents/skills/design-taste-frontend")
        self.cr("install", "cursor", *FE)
        d = self.t / ".agents/skills/design-taste-frontend"
        self.assertTrue(d.is_dir() and not d.is_symlink())

    def test_old_block_marker_migrated(self):
        self.cr("install", "codex", *FAST)
        f = self.t / "AGENTS.md"
        old = f.read_text(encoding="utf-8").replace("generated from AgentRules; edit there", "generated dari ~/AgentRules; edit di sana")
        f.write_text(encoding="utf-8", newline="\n", data=old)
        lk = self.lock()
        lk["files"]["AGENTS.md"]["block_sha"] = hashlib.sha256(old.encode()).hexdigest()
        (self.t / ".callrules.lock").write_text(encoding="utf-8", newline="\n", data=json.dumps(lk))
        self.cr("migrate", "-y")
        self.assertIn("generated from AgentRules", f.read_text(encoding="utf-8"))
        self.assertNotIn("edit di sana", f.read_text(encoding="utf-8"))

    def test_migrate_without_lock_needs_agent(self):
        r = self.cr("migrate", ok=False)
        self.assertIn("callrules install cursor -y", r.stderr)

    def test_refuses_repo_and_home(self):
        self.assertNotEqual(self.cr("install", "cursor", "-C", str(ROOT / "templates/default/rules"), write=False, ok=False).returncode, 0)
        self.assertNotEqual(self.cr("install", "cursor", "-C", str(Path.home()), write=False, ok=False).returncode, 0)

    def test_status_reports_edited_block_and_retargeted_link(self):
        self.cr("install", "cursor,claude", *FAST)
        agents = self.t / "AGENTS.md"
        agents.write_text(encoding="utf-8", newline="\n", data=agents.read_text(encoding="utf-8").replace("# Response", "# Response EDITED", 1))
        link = self.t / ".claude/skills/find-skills"
        link.unlink()
        link.symlink_to(self.t, target_is_directory=True)
        out = self.cr("status").stdout
        self.assertRegex(out, r"edited\s+AGENTS.md")
        self.assertRegex(out, r"edited\s+\.claude/skills/find-skills")

    def test_import_file_tracked_and_removed_with_its_agent(self):
        self.cr("install", "claude", *FAST)
        self.assertEqual(self.lock()["files"]["CLAUDE.md"]["sha"], sha(self.t / "CLAUDE.md"))
        edited = self.t / "GEMINI.md"
        self.cr("install", "claude,gemini", *FAST)
        edited.write_text(encoding="utf-8", newline="\n", data="@./AGENTS.md\n# mine\n")
        self.cr("install", "cursor", *FAST)
        self.assertFalse((self.t / "CLAUDE.md").exists())
        self.assertEqual(edited.read_text(encoding="utf-8"), "@./AGENTS.md\n# mine\n")

    def test_uninstall_dry_run_then_apply_keeps_edits(self):
        self.cr("install", "cursor", *FAST)
        edited = self.t / ".cursor/rules/00-main.mdc"
        edited.write_text(encoding="utf-8", newline="\n", data=edited.read_text(encoding="utf-8") + "\n# mine\n")
        own = self.t / ".cursor/mcp.json"
        data = json.loads(own.read_text(encoding="utf-8"))
        data["mcpServers"]["mine"] = {"command": "x"}
        own.write_text(encoding="utf-8", newline="\n", data=json.dumps(data, indent=2) + "\n")
        out = self.cr("uninstall").stdout
        self.assertIn("(preview)", out)
        self.assertTrue((self.t / ".callrules.lock").is_file())
        self.assertTrue((self.t / ".agents/skills/antislop/SKILL.md").is_file())
        out = self.cr("uninstall", "-y").stdout
        self.assertIn("edited (kept)", out)
        self.assertTrue(edited.read_text(encoding="utf-8").endswith("# mine\n"))
        self.assertFalse((self.t / ".callrules.lock").exists())
        self.assertFalse((self.t / ".agents/skills").exists())
        self.assertFalse((self.t / ".cursor/rules/20-coding.mdc").exists())
        servers = json.loads(own.read_text(encoding="utf-8"))["mcpServers"]
        self.assertEqual(servers, {"mine": {"command": "x"}})
        self.assertNotEqual(self.cr("uninstall", "-y", ok=False).returncode, 0)

    def test_uninstall_ignores_lock_paths_outside_the_project(self):
        project = self.t / "project"
        project.mkdir()
        victim = self.t / "victim.txt"
        victim.write_text("keep\n", encoding="utf-8")
        files = {rel: {"sha": sha(victim)} for rel in ("../victim.txt", victim.as_posix())}
        (project / ".callrules.lock").write_text(json.dumps({"agents": ["claude"], "files": files}), encoding="utf-8")
        r = self.cr("uninstall", "-C", str(project), "-y")
        self.assertEqual(victim.read_text(encoding="utf-8"), "keep\n")
        self.assertIn("outside the project", r.stdout)

    @unittest.skipIf(os.name == "nt", "POSIX permissions")
    def test_mcp_merge_keeps_file_permissions(self):
        config = self.t / ".mcp.json"
        config.write_text('{"mcpServers": {"mine": {"command": "x"}}}', encoding="utf-8")
        config.chmod(0o600)
        self.cr("install", "claude", *FAST)
        self.assertIn("playwright", config.read_text(encoding="utf-8"))
        self.assertEqual(config.stat().st_mode & 0o777, 0o600)

    def test_unexpected_mcp_layout_is_left_untouched(self):
        config = self.t / ".mcp.json"
        for text in ("[]", "1", '{"mcpServers": null}', '{"mcpServers": []}'):
            with self.subTest(text=text):
                config.write_text(text, encoding="utf-8")
                r = self.cr("install", "claude", *FAST)
                self.assertEqual(config.read_text(encoding="utf-8"), text)
                self.assertIn("unexpected JSON layout", r.stdout)
                self.assertTrue((self.t / ".callrules.lock").is_file())

    @unittest.skipIf(os.name == "nt", "symlinks")
    def test_mcp_is_not_written_through_a_symlink(self):
        project, outside = self.t / "project", self.t / "outside"
        project.mkdir()
        outside.mkdir()
        (project / ".cursor").symlink_to(outside, target_is_directory=True)
        self.cr("install", "cursor", "-C", str(project), *FAST)
        self.assertEqual(list(outside.iterdir()), [])

    @unittest.skipIf(os.name == "nt", "symlinks")
    def test_broken_agents_md_symlink_is_kept(self):
        link = self.t / "AGENTS.md"
        link.symlink_to("missing/AGENTS.md")
        self.cr("install", "codex", *FAST)
        self.assertTrue(link.is_symlink())
        self.assertTrue((self.t / ".callrules.lock").is_file())
