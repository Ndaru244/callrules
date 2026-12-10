import json
import subprocess
import sys

from support import FAST, ROOT, Scratch

sys.path.insert(0, str(ROOT / "bin"))
from callruleslib.author import replace_tree  # noqa: E402


class Authoring(Scratch):
    def test_new_rule_glob_registers_and_syncs_precedence(self):
        self.cr("new", "rule", "35-api", "-d", "When editing API handlers", "-g", "**/api/**", cwd=self.home)
        txt = (self.home / "rules/35-api.mdc").read_text(encoding="utf-8")
        self.assertIn("globs: **/api/**\nalwaysApply: false", txt)
        self.assertIn("35-api", self.manifest()["setup"]["rules"])
        self.assertIn("40-versioning, 35-api;", (self.home / "rules/00-main.mdc").read_text(encoding="utf-8"))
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

    def test_new_remove_local_and_upstream(self):
        import tomllib
        self.cr("new", "rule", "55-gone", "-d", "Temporary", "-g", "**/x", "--local", cwd=self.home)
        self.cr("new", "skill", "my-gone", "-d", "Use when gone.", "--local", cwd=self.home)
        self.cr("new", "remove", "rule", "55-gone", cwd=self.home)
        self.cr("new", "remove", "skill", "my-gone", cwd=self.home)
        self.assertFalse((self.home / "local/rules/55-gone.mdc").exists())
        self.assertFalse((self.home / "local/skills/my-gone").exists())
        loc = tomllib.loads((self.home / "local.toml").read_text(encoding="utf-8"))
        self.assertNotIn("55-gone", loc.get("setup", {}).get("rules_add", []))
        self.assertNotIn("my-gone", loc.get("skills", {}))
        self.cr("new", "rule", "35-api", "-d", "When editing API handlers", "-g", "**/api/**", cwd=self.home)
        self.cr("new", "remove", "rule", "35-api", cwd=self.home)
        self.assertFalse((self.home / "rules/35-api.mdc").exists())
        self.assertNotIn("35-api", self.manifest()["setup"]["rules"])
        self.assertNotIn("35-api", (self.home / "rules/00-main.mdc").read_text(encoding="utf-8"))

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

    def test_vendor_replace_keeps_old_on_copy_failure(self):
        dest = self.home / "skills/vendor/keep"
        dest.mkdir(parents=True)
        (dest / "SKILL.md").write_text("safe\n", encoding="utf-8")
        with self.assertRaises(FileNotFoundError):
            replace_tree(self.home / "missing-src", dest)
        self.assertEqual((dest / "SKILL.md").read_text(encoding="utf-8"), "safe\n")
        self.assertFalse((dest.parent / "keep.callrules-new").exists())
        self.assertFalse((dest.parent / "keep.callrules-old").exists())

    def test_vendor_remove_pack_clears_manifest_and_folder(self):
        up, _ = self.make_upstream()
        self.cr("vendor", "add", str(up), "-s", "alpha", "--pack", "demo", "--no-build", cwd=self.home)
        self.cr("vendor", "remove", "demo", "--no-build", cwd=self.home)
        m = self.manifest()
        self.assertNotIn("alpha", m.get("skills", {}))
        self.assertNotIn("demo", m.get("vendor", {}))
        self.assertNotIn("alpha", m["setup"]["skills"])
        self.assertFalse((self.home / "skills/vendor/demo").exists())

    def test_vendor_remove_skill_keeps_pack_pin_until_last(self):
        up, _ = self.make_upstream()
        self.cr("vendor", "add", str(up), "--all", "--pack", "demo", "--no-build", cwd=self.home)
        self.cr("vendor", "remove", "alpha", "--no-build", cwd=self.home)
        m = self.manifest()
        self.assertNotIn("alpha", m["skills"])
        self.assertIn("beta", m["skills"])
        self.assertIn("demo", m["vendor"])
        self.assertTrue((self.home / "skills/vendor/demo/beta/SKILL.md").is_file())
        self.cr("vendor", "remove", "beta", "--no-build", cwd=self.home)
        m = self.manifest()
        self.assertNotIn("demo", m.get("vendor", {}))
        self.assertFalse((self.home / "skills/vendor/demo").exists())

    def test_build_refuses_broken_sources(self):
        (self.home / "rules/00-main.mdc").unlink()
        r = self.cr("build", cwd=self.home, ok=False)
        self.assertIn("build aborted", r.stderr)
