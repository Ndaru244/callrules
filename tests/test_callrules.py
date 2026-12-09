"""End-to-end tests for bin/callrules. Run: python3 -m unittest discover -s tests -v"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "bin" / "callrules"
FAST = ["-x", "design-taste-frontend"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Base(unittest.TestCase):
    home = ROOT

    def setUp(self):
        self.t = Path(tempfile.mkdtemp(prefix="callrules-test-"))

    def tearDown(self):
        shutil.rmtree(self.t, ignore_errors=True)

    def cr(self, *args, cwd=None, ok=True):
        env = dict(os.environ, AGENTRULES_HOME=str(self.home))
        r = subprocess.run([sys.executable, str(CLI), *args], cwd=cwd or self.t, env=env,
                           capture_output=True, text=True, timeout=120)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def lock(self):
        return json.loads((self.t / ".callrules.lock").read_text(encoding="utf-8"))


class Install(Base):
    def test_rerun_is_noop(self):
        self.cr("-a", "cursor", *FAST)
        out = self.cr("-a", "cursor").stdout
        self.assertRegex(out, r"summary: ok \d+\n")

    def test_dry_run_writes_nothing(self):
        self.cr("-a", "cursor,claude", "-n")
        self.assertEqual(list(self.t.iterdir()), [])

    def test_cursor_only_layout(self):
        self.cr("-a", "cursor", *FAST)
        for r in ("00-main", "10-dynamic-access", "20-coding", "30-frontend"):
            self.assertTrue((self.t / f".cursor/rules/{r}.mdc").is_file())
        self.assertFalse((self.t / "AGENTS.md").exists())
        self.assertTrue((self.t / ".agents/skills/antislop/SKILL.md").is_file())
        self.assertTrue((self.t / ".cbmignore").is_file() and (self.t / ".graphifyignore").is_file())

    def test_multi_agent_no_duplicate_rules(self):
        self.cr("-a", "cursor,claude", *FAST)
        self.assertIn("callrules:begin", (self.t / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertFalse((self.t / ".cursor/rules/00-main.mdc").exists())
        self.assertEqual((self.t / "CLAUDE.md").read_text(encoding="utf-8"), "@AGENTS.md\n")
        self.assertTrue((self.t / ".claude/skills/antislop").is_symlink())

    def test_codex_gets_conditional_sections(self):
        self.cr("-a", "codex", *FAST)
        txt = (self.t / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("## Conditional: When reading or editing code files", txt)
        self.assertIn("[mcp_servers.codebase-memory-mcp]", (self.t / ".codex/config.toml").read_text(encoding="utf-8"))

    def test_no_symlink_to_repo(self):
        self.cr("-a", "claude")
        for p in self.t.rglob("*"):
            if p.is_symlink():
                self.assertFalse(os.readlink(p).startswith(str(ROOT)), p)

    def test_description_override_applied(self):
        self.cr("-a", "cursor", *FAST)
        head = (self.t / ".agents/skills/antislop-pixel/SKILL.md").read_text(encoding="utf-8").split("\n---", 1)[0]
        self.assertIn('description: "Reproduce a web UI 1:1', head)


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

    def test_no_mcp(self):
        self.cr("-a", "cursor", "--no-mcp", *FAST)
        self.assertFalse((self.t / ".cursor/mcp.json").exists())


class Safety(Base):
    def test_shared_skills_become_copies_for_claude_only(self):
        self.cr("-a", "cursor,claude", *FAST)
        skill = self.t / ".claude/skills/systematic-debugging"
        contents = {p.relative_to(skill): p.read_bytes() for p in skill.rglob("*") if p.is_file()}
        lock_before = (self.t / ".callrules.lock").read_bytes()
        self.cr("migrate", "-a", "claude")
        self.assertTrue(skill.is_symlink())
        self.assertEqual((self.t / ".callrules.lock").read_bytes(), lock_before)
        self.assertEqual((skill / "SKILL.md").read_bytes(), contents[Path("SKILL.md")])
        self.cr("migrate", "--apply", "-a", "claude")
        self.assertTrue(skill.is_dir())
        self.assertFalse(skill.is_symlink())
        for rel, data in contents.items():
            self.assertEqual((skill / rel).read_bytes(), data)
        self.assertFalse((self.t / ".agents/skills").exists())
        self.assertRegex(self.cr("-a", "claude").stdout, r"summary: ok \d+\n")

    def test_claude_transition_keeps_user_retargeted_skill_link(self):
        self.cr("-a", "cursor,claude", *FAST)
        own = self.t / "own-skill"
        own.mkdir()
        (own / "SKILL.md").write_text("user skill\n", encoding="utf-8")
        skill = self.t / ".claude/skills/systematic-debugging"
        skill.unlink()
        skill.symlink_to(own, target_is_directory=True)
        self.cr("migrate", "--apply", "-a", "claude")
        self.assertTrue(skill.is_symlink())
        self.assertEqual(skill.resolve(), own.resolve())
        self.assertEqual((own / "SKILL.md").read_text(encoding="utf-8"), "user skill\n")
        self.assertEqual(sorted(p.name for p in own.iterdir()), ["SKILL.md"])

    def test_cleanup_keeps_user_directory_symlink(self):
        self.cr("-a", "cursor", *FAST)
        own = self.t / "personal"
        own.mkdir()
        (own / "keep.txt").write_text("keep\n", encoding="utf-8")
        link = self.t / ".cursor/personal"
        link.symlink_to(own, target_is_directory=True)
        self.cr("migrate", "-a", "claude")
        self.assertTrue(link.is_symlink())
        self.cr("migrate", "--apply", "-a", "claude")
        self.assertTrue(link.is_symlink())
        self.assertEqual((link / "keep.txt").read_text(encoding="utf-8"), "keep\n")
        self.assertFalse((self.t / ".cursor/rules").exists())

    def test_cleanup_keeps_user_empty_directory(self):
        self.cr("-a", "cursor", *FAST)
        own = self.t / ".cursor/personal"
        own.mkdir()
        self.cr("migrate", "--apply", "-a", "claude")
        self.assertTrue(own.is_dir())
        self.assertFalse((self.t / ".cursor/rules").exists())

    def test_edited_file_never_overwritten(self):
        self.cr("-a", "cursor", *FAST)
        f = self.t / ".cursor/rules/00-main.mdc"
        f.write_text(encoding="utf-8", newline="\n", data=f.read_text(encoding="utf-8") + "\n# mine\n")
        self.cr("migrate", "--apply")
        self.assertTrue(f.read_text(encoding="utf-8").endswith("# mine\n"))
        self.assertIn("edited", self.cr("status").stdout)

    def test_migrate_updates_unedited_outdated_file(self):
        self.cr("-a", "cursor", *FAST)
        f = self.t / ".cursor/rules/20-coding.mdc"
        want = f.read_text(encoding="utf-8")
        f.write_text(encoding="utf-8", newline="\n", data="old version\n")
        lk = self.lock()
        lk["files"][".cursor/rules/20-coding.mdc"]["sha"] = sha(f)
        (self.t / ".callrules.lock").write_text(encoding="utf-8", newline="\n", data=json.dumps(lk))
        self.assertIn("update available", self.cr("-a", "cursor").stdout)
        self.assertEqual(f.read_text(encoding="utf-8"), "old version\n")
        self.cr("migrate", "--apply")
        self.assertEqual(f.read_text(encoding="utf-8"), want)

    def test_switch_agents_removes_only_unedited(self):
        self.cr("-a", "cursor", *FAST)
        (self.t / ".cursor/rules/10-dynamic-access.mdc").write_text(encoding="utf-8", newline="\n", data="edited\n")
        out = self.cr("-a", "cursor,claude").stdout
        self.assertFalse((self.t / ".cursor/rules/00-main.mdc").exists())
        self.assertTrue((self.t / ".cursor/rules/10-dynamic-access.mdc").exists())
        self.assertIn("edited (kept)", out)

    def test_existing_mcp_entries_kept(self):
        (self.t / ".cursor").mkdir()
        (self.t / ".cursor/mcp.json").write_text(encoding="utf-8", newline="\n", data=json.dumps({"mcpServers": {"mine": {"command": "x"}}}))
        self.cr("-a", "cursor", *FAST)
        servers = json.loads((self.t / ".cursor/mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        self.assertIn("mine", servers)
        self.assertIn("codebase-memory-mcp", servers)

    def test_invalid_json_untouched(self):
        (self.t / ".cursor").mkdir()
        (self.t / ".cursor/mcp.json").write_text(encoding="utf-8", newline="\n", data="{ // comment\n}")
        out = self.cr("-a", "cursor", *FAST).stdout
        self.assertIn("invalid JSON", out)
        self.assertEqual((self.t / ".cursor/mcp.json").read_text(encoding="utf-8"), "{ // comment\n}")

    def test_user_agents_md_untouched(self):
        (self.t / "AGENTS.md").write_text(encoding="utf-8", newline="\n", data="# my project\n")
        self.cr("-a", "cursor,claude", *FAST)
        self.assertEqual((self.t / "AGENTS.md").read_text(encoding="utf-8"), "# my project\n")
        self.assertTrue((self.t / ".cursor/rules/00-main.mdc").is_file())

    def test_existing_user_file_skipped(self):
        (self.t / ".cbmignore").write_text(encoding="utf-8", newline="\n", data="mine\n")
        self.cr("-a", "cursor", *FAST)
        self.assertEqual((self.t / ".cbmignore").read_text(encoding="utf-8"), "mine\n")

    def test_old_repo_symlink_replaced_by_copy(self):
        (self.t / ".agents/skills").mkdir(parents=True)
        src = ROOT / "skills/vendor/taste-skill/design-taste-frontend"
        os.symlink(src, self.t / ".agents/skills/design-taste-frontend")
        self.cr("-a", "cursor")
        d = self.t / ".agents/skills/design-taste-frontend"
        self.assertTrue(d.is_dir() and not d.is_symlink())

    def test_old_block_marker_migrated(self):
        self.cr("-a", "codex", *FAST)
        f = self.t / "AGENTS.md"
        old = f.read_text(encoding="utf-8").replace("generated from AgentRules; edit there", "generated dari ~/AgentRules; edit di sana")
        f.write_text(encoding="utf-8", newline="\n", data=old)
        lk = self.lock()
        lk["files"]["AGENTS.md"]["block_sha"] = hashlib.sha256(old.encode()).hexdigest()
        (self.t / ".callrules.lock").write_text(encoding="utf-8", newline="\n", data=json.dumps(lk))
        self.cr("migrate", "--apply")
        self.assertIn("generated from AgentRules", f.read_text(encoding="utf-8"))
        self.assertNotIn("edit di sana", f.read_text(encoding="utf-8"))

    def test_migrate_without_lock_needs_agent(self):
        r = self.cr("migrate", ok=False)
        self.assertIn("-a claude", r.stderr)

    def test_refuses_repo_and_home(self):
        self.assertNotEqual(self.cr(str(ROOT / "rules"), "-n", ok=False).returncode, 0)
        self.assertNotEqual(self.cr(str(Path.home()), "-n", ok=False).returncode, 0)


class Scratch(Base):
    """Scratch AGENTRULES_HOME: copies of rules/manifest/templates, skills/local copied, vendor packs symlinked."""

    def setUp(self):
        super().setUp()
        self.home = Path(tempfile.mkdtemp(prefix="callrules-home-"))
        for d in ("rules", "templates"):
            shutil.copytree(ROOT / d, self.home / d)
        shutil.copy(ROOT / "manifest.toml", self.home)
        shutil.copytree(ROOT / "skills/local", self.home / "skills/local")
        (self.home / "skills/vendor").mkdir()
        for pack in (ROOT / "skills/vendor").iterdir():
            os.symlink(pack, self.home / "skills/vendor" / pack.name)
        shutil.copytree(ROOT / "bin", self.home / "bin")

    def tearDown(self):
        super().tearDown()
        shutil.rmtree(self.home, ignore_errors=True)

    def manifest(self):
        import tomllib
        return tomllib.loads((self.home / "manifest.toml").read_text(encoding="utf-8"))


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
        result = subprocess.run([sys.executable, str(launcher), "--no-mcp"], cwd=self.t,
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


class Authoring(Scratch):
    def test_new_rule_glob_registers_and_syncs_precedence(self):
        self.cr("new", "rule", "35-api", "-d", "When editing API handlers", "-g", "**/api/**", cwd=self.home)
        txt = (self.home / "rules/35-api.mdc").read_text(encoding="utf-8")
        self.assertIn("globs: **/api/**\nalwaysApply: false", txt)
        self.assertIn("35-api", self.manifest()["setup"]["rules"])
        self.assertIn("30-frontend, 35-api;", (self.home / "rules/00-main.mdc").read_text(encoding="utf-8"))
        self.assertIn("placeholder", self.cr("doctor", cwd=self.home).stdout)

    def test_new_rule_ranges(self):
        self.cr("new", "rule", "15-net", "-d", "Network limits", cwd=self.home)
        self.assertIn("alwaysApply: true", (self.home / "rules/15-net.mdc").read_text(encoding="utf-8"))
        self.cr("new", "rule", "25-tests", "-d", "When editing tests", cwd=self.home)
        self.assertIn("**/*.ts", (self.home / "rules/25-tests.mdc").read_text(encoding="utf-8"))
        r = self.cr("new", "rule", "55-design", "-d", "x", cwd=self.home, ok=False)
        self.assertIn("project", r.stderr)
        self.assertNotEqual(self.cr("new", "rule", "40-db", "-d", "x", cwd=self.home, ok=False).returncode, 0)
        self.assertNotEqual(self.cr("new", "rule", "Bad", "-d", "x", cwd=self.home, ok=False).returncode, 0)

    def test_new_skill(self):
        self.cr("new", "skill", "release-notes", "-d", "Use when writing release notes.", "--optional", cwd=self.home)
        self.assertTrue((self.home / "skills/local/release-notes/SKILL.md").is_file())
        m = self.manifest()
        self.assertEqual(m["skills"]["release-notes"]["path"], "skills/local/release-notes")
        self.assertIn("release-notes", m["optional"]["skills"])
        self.assertNotEqual(self.cr("new", "skill", "release-notes", "-d", "x", cwd=self.home, ok=False).returncode, 0)

    def test_additive_local_keys(self):
        (self.home / "local.toml").write_text(encoding="utf-8", newline="\n", data=
            '[setup]\nskills_add = ["ponytail"]\nskills_drop = ["design-taste-frontend", "antislop-pixel"]\nmcp_drop = ["playwright"]\n')
        self.cr("-a", "cursor")
        skills = sorted(p.name for p in (self.t / ".agents/skills").iterdir())
        self.assertIn("ponytail", skills)
        self.assertIn("antislop", skills)
        self.assertNotIn("design-taste-frontend", skills)
        self.assertNotIn("antislop-pixel", skills)
        self.assertEqual(list(self.servers_of(".cursor/mcp.json")), ["codebase-memory-mcp"])

    def servers_of(self, rel):
        return json.loads((self.t / rel).read_text(encoding="utf-8"))["mcpServers"]

    def test_new_local_rule_and_skill(self):
        manifest_before = (self.home / "manifest.toml").read_text(encoding="utf-8")
        main_before = (self.home / "rules/00-main.mdc").read_text(encoding="utf-8")
        self.cr("new", "rule", "55-gnome", "-d", "When editing GNOME extensions", "-g", "**/extension.js", "--local", cwd=self.home)
        self.cr("new", "rule", "95-style", "-d", "My answer style", "--always", "--local", cwd=self.home)
        self.cr("new", "skill", "my-flow", "-d", "Use when releasing my apps.", "--local", cwd=self.home)
        self.assertEqual((self.home / "manifest.toml").read_text(encoding="utf-8"), manifest_before)
        self.assertEqual((self.home / "rules/00-main.mdc").read_text(encoding="utf-8"), main_before)
        self.assertIn("alwaysApply: true", (self.home / "local/rules/95-style.mdc").read_text(encoding="utf-8"))
        import tomllib
        raw = (self.home / "local.toml").read_text(encoding="utf-8")
        self.assertNotIn("[setup]\n\n", raw)
        loc = tomllib.loads(raw)
        self.assertEqual(loc["setup"]["rules_add"], ["55-gnome", "95-style"])
        self.assertEqual(loc["setup"]["skills_add"], ["my-flow"])
        self.assertEqual(loc["skills"]["my-flow"]["path"], "local/skills/my-flow")
        self.cr("-a", "cursor", *FAST)
        self.assertTrue((self.t / ".cursor/rules/55-gnome.mdc").is_file())
        self.assertTrue((self.t / ".agents/skills/my-flow/SKILL.md").is_file())
        doc = self.cr("doctor", cwd=self.home).stdout
        self.assertNotIn("numbers 50+", doc)
        self.assertNotIn("Precedence", doc)
        self.assertIn("placeholder", doc)

    def make_upstream(self):
        up = self.t / "upstream"
        for name in ("alpha", "beta"):
            (up / "skills" / name).mkdir(parents=True)
            (up / "skills" / name / "SKILL.md").write_text(encoding="utf-8", newline="\n", data=f"---\nname: {name}\ndescription: Use when testing {name}.\n---\n\nv1\n")
        (up / "LICENSE").write_text(encoding="utf-8", newline="\n", data="MIT License\n\nCopyright (c) test\n")
        g = ["git", "-C", str(up), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", "init", "-q", str(up)], check=True)
        subprocess.run([*g, "add", "-A"], check=True)
        subprocess.run([*g, "commit", "-qm", "v1"], check=True)
        return up, g

    def test_vendor_add_and_update(self):
        up, g = self.make_upstream()
        r = self.cr("vendor", "add", str(up), cwd=self.home, ok=False)
        self.assertIn("-s", r.stderr)
        self.cr("vendor", "add", str(up), "-s", "alpha", "--pack", "demo", "--no-build", cwd=self.home)
        dest = self.home / "skills/vendor/demo"
        self.assertTrue((dest / "alpha/SKILL.md").is_file() and (dest / "LICENSE").is_file())
        m = self.manifest()
        self.assertEqual(m["vendor"]["demo"]["license"], "MIT")
        self.assertEqual(m["skills"]["alpha"]["path"], "skills/vendor/demo/alpha")
        self.assertIn("alpha", m["setup"]["skills"])
        old = m["vendor"]["demo"]["commit"]
        (up / "skills/alpha/SKILL.md").write_text(encoding="utf-8", newline="\n", data="---\nname: alpha\ndescription: Use when testing alpha.\n---\n\nv2\n")
        subprocess.run([*g, "commit", "-qam", "v2"], check=True)
        self.cr("vendor", "update", "demo", "--no-build", cwd=self.home)
        self.assertTrue((dest / "alpha/SKILL.md").read_text(encoding="utf-8").endswith("v2\n"))
        self.assertNotEqual(self.manifest()["vendor"]["demo"]["commit"], old)
        self.assertIn("up to date", self.cr("vendor", "update", "demo", "--no-build", cwd=self.home).stdout)
        self.assertIn("  OK", self.cr("doctor", cwd=self.home).stdout)

    def test_build_refuses_broken_sources(self):
        (self.home / "rules/00-main.mdc").unlink()
        r = self.cr("build", cwd=self.home, ok=False)
        self.assertIn("build aborted", r.stderr)


class Mcp(Scratch):
    def test_codex_toml_indented_headers_keep_user_tables(self):
        import tomllib
        for indent in ("", "  "):
            with self.subTest(indent=indent):
                shutil.copy(ROOT / "manifest.toml", self.home)
                project = self.t / f"project-{len(indent)}"
                project.mkdir()
                self.cr("-a", "codex", "-x", "design-taste-frontend,playwright", cwd=project)
                p = project / ".codex/config.toml"
                personal = '\n  [mcp_servers.personal]\ncommand = "personal-server"\n\n\t[projects."/my/project"]\ntrust_level = "trusted"\n'
                txt = p.read_text(encoding="utf-8").replace('[mcp_servers.codebase-memory-mcp]',
                                                           indent + '[mcp_servers."codebase-memory-mcp"]') + personal
                p.write_text(txt, encoding="utf-8")
                before = tomllib.loads(txt)
                self.set_cbm_args(["--fast", indent])
                self.cr("migrate", cwd=project)
                self.assertEqual(p.read_text(encoding="utf-8"), txt)
                self.cr("migrate", "--apply", cwd=project)
                after = tomllib.loads(p.read_text(encoding="utf-8"))
                before["mcp_servers"]["codebase-memory-mcp"]["args"] = ["--fast", indent]
                self.assertEqual(after, before)
                self.assertTrue(p.read_text(encoding="utf-8").endswith(personal.lstrip("\n")))
                self.cr("migrate", "--apply", "-x", "design-taste-frontend,playwright,codebase-memory-mcp", cwd=project)
                before["mcp_servers"].pop("codebase-memory-mcp")
                self.assertEqual(tomllib.loads(p.read_text(encoding="utf-8")), before)
                self.assertTrue(p.read_text(encoding="utf-8").endswith(personal.lstrip("\n")))

    def test_codex_toml_unsupported_layout_is_untouched(self):
        import tomllib
        self.cr("-a", "codex", "-x", "design-taste-frontend,playwright")
        p = self.t / ".codex/config.toml"
        server = tomllib.loads(p.read_text(encoding="utf-8"))["mcp_servers"]["codebase-memory-mcp"]
        txt = ('mcp_servers = { codebase-memory-mcp = { command = ' + json.dumps(server["command"])
               + ', args = ' + json.dumps(server["args"]) + ' } }\n')
        p.write_text(txt, encoding="utf-8")
        tracked = self.lock()["files"][".codex/config.toml"]
        self.set_cbm_args(["--fast"])
        out = self.cr("migrate", "--apply").stdout
        self.assertIn("unsupported TOML layout", out)
        self.assertEqual(p.read_text(encoding="utf-8"), txt)
        self.assertEqual(self.lock()["files"][".codex/config.toml"], tracked)

    def test_build_with_remote_mcp_in_local_setup(self):
        (self.home / "local.toml").write_text(
            '[setup]\nskills = ["systematic-debugging"]\nmcp = ["context7"]\n', encoding="utf-8")
        self.cr("build", cwd=self.home)
        for agent in ("cursor", "claude", "codex", "gemini", "antigravity", "copilot", "generic"):
            lock = json.loads((self.home / "kits" / agent / "files/.callrules.lock").read_text(encoding="utf-8"))
            servers = [info["mcp"] for info in lock["files"].values() if "mcp" in info]
            self.assertEqual(len(servers), 0 if agent == "generic" else 1)
            if servers:
                self.assertEqual(list(servers[0]), ["context7"])

    def set_cbm_args(self, args):
        p = self.home / "manifest.toml"
        txt = p.read_text(encoding="utf-8").replace('command = "codebase-memory-mcp"\nargs = []',
                                    f'command = "codebase-memory-mcp"\nargs = {json.dumps(args)}')
        self.assertIn(json.dumps(args), txt)
        p.write_text(encoding="utf-8", newline="\n", data=txt)

    def servers(self, rel=".cursor/mcp.json"):
        return json.loads((self.t / rel).read_text(encoding="utf-8"))["mcpServers"]

    def test_placeholders_resolved(self):
        self.cr("-a", "cursor", *FAST)
        args = self.servers()["playwright"]["args"]
        self.assertFalse(any("{" in x for x in args))
        if "--executable-path" in args:
            self.assertTrue(os.access(args[args.index("--executable-path") + 1], os.X_OK))

    def test_definition_change_updates_unedited_server(self):
        self.cr("-a", "cursor", *FAST)
        self.set_cbm_args(["--fast"])
        self.assertIn("MCP update available", self.cr("-a", "cursor").stdout)
        self.cr("migrate", "--apply")
        self.assertEqual(self.servers()["codebase-memory-mcp"]["args"], ["--fast"])

    def test_user_edited_server_and_own_servers_kept(self):
        self.cr("-a", "cursor", *FAST)
        data = json.loads((self.t / ".cursor/mcp.json").read_text(encoding="utf-8"))
        data["mcpServers"]["codebase-memory-mcp"]["args"] = ["--mine"]
        data["mcpServers"]["own"] = {"command": "x"}
        (self.t / ".cursor/mcp.json").write_text(encoding="utf-8", newline="\n", data=json.dumps(data))
        self.set_cbm_args(["--fast"])
        self.cr("migrate", "--apply", "-x", "playwright")
        s = self.servers()
        self.assertEqual(s["codebase-memory-mcp"]["args"], ["--mine"])
        self.assertIn("own", s)
        self.assertNotIn("playwright", s)

    def test_codex_toml_update_keeps_other_content(self):
        (self.t / ".codex").mkdir()
        (self.t / ".codex/config.toml").write_text(encoding="utf-8", newline="\n", data='model = "x"\n\n[mcp_servers.own]\ncommand = "y"\n')
        self.cr("-a", "codex", *FAST)
        self.set_cbm_args(["--fast"])
        self.cr("migrate", "--apply")
        import tomllib
        cfg = tomllib.loads((self.t / ".codex/config.toml").read_text(encoding="utf-8"))
        self.assertEqual(cfg["model"], "x")
        self.assertEqual(cfg["mcp_servers"]["own"], {"command": "y"})
        self.assertEqual(cfg["mcp_servers"]["codebase-memory-mcp"]["args"], ["--fast"])

    def test_dropping_agent_removes_its_mcp_file(self):
        self.cr("-a", "cursor", *FAST)
        self.cr("-a", "claude")
        self.assertFalse((self.t / ".cursor/mcp.json").exists())
        self.assertIn("codebase-memory-mcp", self.servers(".mcp.json"))


class Doctor(Base):
    def test_doctor_ok(self):
        out = self.cr("doctor", cwd=ROOT).stdout
        self.assertIn("  OK", out)
        self.assertNotIn("ERROR", out)


@unittest.skipUnless((ROOT / "kits/claude/files").is_dir(), "run `callrules build` first")
class Kits(Base):
    def test_install_matches_kit(self):
        for agent in ("cursor", "claude", "codex"):
            t = self.t / agent
            t.mkdir()
            self.cr("-a", agent, cwd=t)
            r = subprocess.run(["diff", "-rq", "--exclude=.callrules.lock", str(t), str(ROOT / "kits" / agent / "files")],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
