import json
import subprocess
import sys

from support import FAST, FE, ROOT, Scratch

sys.path.insert(0, str(ROOT / "bin"))
from callruleslib.author import replace_tree  # noqa: E402


class Authoring(Scratch):
    def show(self, profile):
        return json.loads(self.cr("profile", "show", profile, "--json", cwd=self.home).stdout)

    def test_new_rule_glob_registers_and_syncs_precedence(self):
        self.cr("rule", "new", "35-api", "-d", "When editing API handlers", "-g", "**/api/**", "-y", cwd=self.home)
        txt = (self.home / "templates/default/rules/35-api.mdc").read_text(encoding="utf-8")
        self.assertIn("globs: **/api/**\nalwaysApply: false", txt)
        self.assertIn("30-frontend, 35-api, 40-versioning;", (self.home / "templates/default/rules/00-main.mdc").read_text(encoding="utf-8"))
        self.assertIn("35-api", self.show("backend-template")["rules"])
        self.assertIn("placeholder", self.cr("doctor", cwd=self.home).stdout)

    def test_new_rule_ranges(self):
        self.cr("rule", "new", "15-net", "-d", "Network limits", "-y", cwd=self.home)
        self.assertIn("alwaysApply: true", (self.home / "templates/default/rules/15-net.mdc").read_text(encoding="utf-8"))
        self.cr("rule", "new", "25-tests", "-d", "When editing tests", "-y", cwd=self.home)
        self.assertIn("**/*.ts", (self.home / "templates/default/rules/25-tests.mdc").read_text(encoding="utf-8"))
        r = self.cr("rule", "new", "55-design", "-d", "x", "-y", cwd=self.home, ok=False)
        self.assertIn("project", r.stderr)
        self.assertNotEqual(self.cr("rule", "new", "40-db", "-d", "x", "-y", cwd=self.home, ok=False).returncode, 0)
        self.assertNotEqual(self.cr("rule", "new", "Bad", "-d", "x", "-y", cwd=self.home, ok=False).returncode, 0)

    def test_new_remove_local_and_upstream(self):
        import tomllib
        self.cr("rule", "new", "55-gone", "-d", "Temporary", "-g", "**/x", "--local", "-y", cwd=self.home)
        self.cr("skill", "new", "my-gone", "-d", "Use when gone.", "--local", "-y", cwd=self.home)
        self.cr("rule", "remove", "55-gone", "-y", cwd=self.home)
        self.cr("skill", "remove", "my-gone", "-y", cwd=self.home)
        self.assertFalse((self.home / "local/rules/55-gone.mdc").exists())
        self.assertFalse((self.home / "local/skills/my-gone").exists())
        loc = tomllib.loads((self.home / "local/config.toml").read_text(encoding="utf-8"))
        overlay = tomllib.loads((self.home / "local/profiles/default/profile.toml").read_text(encoding="utf-8"))
        self.assertEqual(overlay, {"rules": [], "skills": []})
        self.assertNotIn("my-gone", loc.get("skills", {}))
        self.cr("rule", "new", "35-api", "-d", "When editing API handlers", "-g", "**/api/**", "-y", cwd=self.home)
        self.cr("rule", "remove", "35-api", "-y", cwd=self.home)
        self.assertFalse((self.home / "templates/default/rules/35-api.mdc").exists())
        self.assertNotIn("35-api", (self.home / "templates/default/rules/00-main.mdc").read_text(encoding="utf-8"))

    def test_new_skill(self):
        self.cr("skill", "new", "release-notes", "-d", "Use when writing release notes.", "--to", "frontend-template,backend-template", "-y", cwd=self.home)
        self.assertTrue((self.home / "templates/extras/skills/local/release-notes/SKILL.md").is_file())
        m = self.manifest()
        self.assertEqual(m["skills"]["release-notes"]["path"], "templates/extras/skills/local/release-notes")
        self.assertIn("release-notes", self.show("backend-template")["skills"])
        self.assertNotIn("release-notes", self.show("default")["skills"])
        self.cr("skill", "new", "changelog", "-d", "Use when writing a changelog.", "-y", cwd=self.home)
        self.assertIn("changelog", self.show("default")["skills"])
        self.cr("skill", "new", "api-docs", "-d", "Use when documenting an API.", "--to", "backend-template", "-y", cwd=self.home)
        self.assertTrue((self.home / "templates/profiles/backend-template/skills/local/api-docs/SKILL.md").is_file())
        self.assertIn("api-docs", self.show("backend-template")["skills"])
        self.assertNotIn("api-docs", self.show("frontend-template")["skills"])
        self.assertNotEqual(self.cr("skill", "new", "release-notes", "-d", "x", "-y", cwd=self.home, ok=False).returncode, 0)

    def test_migrate_moves_legacy_local_toml_into_overlay(self):
        legacy = self.home / "local.toml"
        legacy.write_text(encoding="utf-8", newline="\n", data=
            '[user]\nname = "x"\n[setup]\nskills_add = ["ponytail"]\nskills_drop = ["design-taste-frontend", "antislop-pixel"]\nmcp_drop = ["playwright"]\n')
        self.assertIn("no longer read", self.cr("doctor", cwd=self.home, ok=False).stdout)
        self.assertIn("drop += playwright", self.cr("migrate", cwd=self.home).stdout)
        self.assertTrue(legacy.exists())
        self.cr("migrate", "-y", cwd=self.home)
        self.assertFalse(legacy.exists())
        self.assertEqual((self.home / "local/config.toml").read_text(encoding="utf-8"), '[user]\nname = "x"\n')
        self.cr("install", "cursor", *FE)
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
        main_before = (self.home / "templates/default/rules/00-main.mdc").read_text(encoding="utf-8")
        self.cr("rule", "new", "55-gnome", "-d", "When editing GNOME extensions", "-g", "**/extension.js", "--local", "-y", cwd=self.home)
        self.cr("rule", "new", "95-style", "-d", "My answer style", "--always", "--local", "-y", cwd=self.home)
        self.cr("skill", "new", "my-flow", "-d", "Use when releasing my apps.", "--local", "-y", cwd=self.home)
        self.assertEqual((self.home / "manifest.toml").read_text(encoding="utf-8"), manifest_before)
        self.assertEqual((self.home / "templates/default/rules/00-main.mdc").read_text(encoding="utf-8"), main_before)
        self.assertIn("alwaysApply: true", (self.home / "local/rules/95-style.mdc").read_text(encoding="utf-8"))
        import tomllib
        loc = tomllib.loads((self.home / "local/config.toml").read_text(encoding="utf-8"))
        overlay = tomllib.loads((self.home / "local/profiles/default/profile.toml").read_text(encoding="utf-8"))
        self.assertEqual(overlay["rules"], ["55-gnome", "95-style"])
        self.assertEqual(overlay["skills"], ["my-flow"])
        self.assertEqual(loc["skills"]["my-flow"]["path"], "local/skills/my-flow")
        self.cr("install", "cursor", *FAST)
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

    def test_vendor_manifest_accepts_windows_path(self):
        import tomllib
        from callruleslib.author import toml_basic
        repo = "C:\\Users\\RUNNER\\AppData\\Local\\Temp\\upstream"
        text = f'[vendor.demo]\nrepo = {toml_basic(repo)}\ncommit = "abc"\n'
        self.assertEqual(tomllib.loads(text)["vendor"]["demo"]["repo"], repo)

    def test_vendor_add_and_update(self):
        up, g = self.make_upstream()
        r = self.cr("vendor", "add", str(up), cwd=self.home, ok=False)
        self.assertIn("-s", r.stderr)
        self.cr("vendor", "add", str(up), "-s", "alpha", "--pack", "demo", "-y", cwd=self.home)
        dest = self.home / "templates/extras/skills/vendor/demo"
        self.assertTrue((dest / "alpha/SKILL.md").is_file() and (dest / "LICENSE").is_file())
        m = self.manifest()
        self.assertEqual(m["vendor"]["demo"]["license"], "MIT")
        self.assertEqual(m["skills"]["alpha"]["path"], "templates/extras/skills/vendor/demo/alpha")
        fe = self.home / "templates/profiles/frontend-template/profile.toml"
        fe.write_text(fe.read_text(encoding="utf-8").replace('skills = []', 'skills = ["alpha"]'), encoding="utf-8")
        old = m["vendor"]["demo"]["commit"]
        (up / "skills/alpha/SKILL.md").write_text(encoding="utf-8", newline="\n", data="---\nname: alpha\ndescription: Use when testing alpha.\n---\n\nv2\n")
        subprocess.run([*g, "commit", "-qam", "v2"], check=True)
        self.cr("vendor", "update", "demo", "-y", cwd=self.home)
        self.assertTrue((dest / "alpha/SKILL.md").read_text(encoding="utf-8").endswith("v2\n"))
        self.assertNotEqual(self.manifest()["vendor"]["demo"]["commit"], old)
        self.assertIn("up to date", self.cr("vendor", "update", "demo", "-y", cwd=self.home).stdout)
        self.assertIn("  OK", self.cr("doctor", cwd=self.home).stdout)

    def test_vendor_replace_keeps_old_on_copy_failure(self):
        dest = self.home / "templates/extras/skills/vendor/keep"
        dest.mkdir(parents=True)
        (dest / "SKILL.md").write_text("safe\n", encoding="utf-8")
        with self.assertRaises(FileNotFoundError):
            replace_tree(self.home / "missing-src", dest)
        self.assertEqual((dest / "SKILL.md").read_text(encoding="utf-8"), "safe\n")
        self.assertFalse((dest.parent / "keep.callrules-new").exists())
        self.assertFalse((dest.parent / "keep.callrules-old").exists())

    def test_vendor_remove_pack_clears_manifest_and_folder(self):
        up, _ = self.make_upstream()
        self.cr("vendor", "add", str(up), "-s", "alpha", "--pack", "demo", "-y", cwd=self.home)
        fe = self.home / "templates/profiles/frontend-template/profile.toml"
        fe.write_text(fe.read_text(encoding="utf-8").replace('skills = []', 'skills = ["alpha"]'), encoding="utf-8")
        self.cr("vendor", "remove", "demo", "-y", cwd=self.home)
        m = self.manifest()
        self.assertNotIn("alpha", m.get("skills", {}))
        self.assertNotIn("demo", m.get("vendor", {}))
        self.assertNotIn("alpha", (self.home / "templates/profiles/frontend-template/profile.toml").read_text(encoding="utf-8"))
        self.assertFalse((self.home / "templates/extras/skills/vendor/demo").exists())

    def test_vendor_remove_skill_keeps_pack_pin_until_last(self):
        up, _ = self.make_upstream()
        self.cr("vendor", "add", str(up), "--all", "--pack", "demo", "-y", cwd=self.home)
        self.cr("vendor", "remove", "alpha", "-y", cwd=self.home)
        m = self.manifest()
        self.assertNotIn("alpha", m["skills"])
        self.assertIn("beta", m["skills"])
        self.assertIn("demo", m["vendor"])
        self.assertTrue((self.home / "templates/extras/skills/vendor/demo/beta/SKILL.md").is_file())
        self.cr("vendor", "remove", "beta", "-y", cwd=self.home)
        m = self.manifest()
        self.assertNotIn("demo", m.get("vendor", {}))
        self.assertFalse((self.home / "templates/extras/skills/vendor/demo").exists())

    def test_build_refuses_broken_sources(self):
        (self.home / "templates/default/rules/00-main.mdc").unlink()
        r = self.cr("kit", "build", "all", cwd=self.home, ok=False)
        self.assertIn("build aborted", r.stderr)
