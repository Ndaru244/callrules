import contextlib, io, json, sys, tomllib

from support import ROOT, Scratch

sys.path.insert(0, str(ROOT / "bin"))
from callruleslib import ui  # noqa: E402


def answers(*xs):
    it = iter(xs)
    return lambda _prompt="": next(it)


class Cli(Scratch):
    def home_cr(self, *args, **kw):
        return self.cr(*args, cwd=self.home, **kw)

    def toml(self, rel):
        return tomllib.loads((self.home / rel).read_text(encoding="utf-8"))

    def test_writing_commands_preview_without_yes(self):
        before = sorted(p.relative_to(self.home) for p in self.home.rglob("*") if "vendor" not in p.parts)
        self.home_cr("profile", "new", "web-shop", "-e", "frontend-template")
        self.home_cr("rule", "new", "35-api", "-d", "API handlers", "-g", "**/api/**")
        self.home_cr("mcp", "add", "docs", "--url", "https://example.com/mcp")
        self.assertIn("(preview)", self.cr("install", "cursor", write=False).stdout)
        self.assertEqual(sorted(p.relative_to(self.home) for p in self.home.rglob("*") if "vendor" not in p.parts), before)
        self.assertEqual(list(self.t.iterdir()), [])

    def test_dir_flag_works_before_and_after_the_command(self):
        self.cr("-C", str(self.t), "install", "codex", "--no-mcp", "-y", cwd=self.home)
        self.assertEqual(self.lock()["agents"], ["codex"])
        self.assertIn("ok", self.cr("status", "-C", str(self.t), cwd=self.home).stdout)
        self.assertIn("ok", self.cr("-C", str(self.t), "status", cwd=self.home).stdout)

    def test_profile_new_add_drop_remove(self):
        self.home_cr("profile", "new", "web-shop", "-e", "frontend-template", "--label", "Web Shop", "-y")
        path = "local/profiles/web-shop/profile.toml"
        self.assertEqual(self.toml(path)["extends"], ["frontend-template"])
        self.home_cr("profile", "add", "web-shop", "ponytail,context7", "-y")
        self.home_cr("profile", "drop", "web-shop", "antislop-pixel", "-y")
        data = self.toml(path)
        self.assertEqual((data["label"], data["skills"], data["mcp"], data["drop"]), ("Web Shop", ["ponytail"], ["context7"], ["antislop-pixel"]))
        show = json.loads(self.home_cr("profile", "show", "web-shop", "--json").stdout)
        self.assertIn("ponytail", show["skills"])
        self.assertNotIn("antislop-pixel", show["skills"])
        self.assertEqual(self.home_cr("profile", "drop", "web-shop", "00-main", "-y", ok=False).returncode, 2)
        self.assertIn("did you mean ponytail", self.home_cr("profile", "add", "web-shop", "ponytial", "-y", ok=False).stderr)
        self.assertEqual(self.home_cr("profile", "new", "claude", "-y", ok=False).returncode, 2)
        self.home_cr("profile", "remove", "web-shop", "-y")
        self.assertFalse((self.home / "local/profiles/web-shop").exists())
        self.home_cr("profile", "add", "default", "ponytail", "-y")
        self.assertEqual(self.toml("local/profiles/default/profile.toml")["skills"], ["ponytail"])
        self.assertIn("ponytail", json.loads(self.home_cr("profile", "show", "backend-template", "--json").stdout)["skills"])

    def test_rule_new_to_one_profile_lives_in_its_folder(self):
        self.home_cr("rule", "new", "35-api", "-d", "API handlers", "-g", "**/api/**", "--to", "backend-template", "-y")
        self.assertTrue((self.home / "templates/profiles/backend-template/rules/35-api.md").is_file())
        rows = {r["rule"]: r for r in json.loads(self.home_cr("rule", "list", "--json").stdout)}
        self.assertEqual(rows["35-api"]["profiles"], ["backend-template"])
        self.home_cr("rule", "remove", "35-api", "-y")
        self.assertFalse((self.home / "templates/profiles/backend-template/rules/35-api.md").exists())
        self.assertEqual(self.home_cr("rule", "remove", "00-main", "-y", ok=False).returncode, 2)

    def test_mcp_add_list_remove(self):
        self.home_cr("mcp", "add", "docs", "--command", "docs-server", "--args", "--port 3000", "--to", "backend-template", "-y")
        self.assertEqual(self.toml("local/config.toml")["mcp"]["docs"], {"command": "docs-server", "args": ["--port", "3000"]})
        rows = {r["mcp"]: r for r in json.loads(self.home_cr("mcp", "list", "--json").stdout)}
        self.assertEqual(rows["docs"]["profiles"], ["backend-template"])
        self.home_cr("mcp", "add", "shared", "--url", "https://example.com/mcp", "--cloud", "--global", "-y")
        self.assertEqual(self.toml("templates/extras/mcp/shared.toml"), {"url": "https://example.com/mcp", "cloud": True})
        self.assertEqual(self.home_cr("mcp", "remove", "shared", "-y", ok=False).returncode, 2)
        self.home_cr("mcp", "remove", "shared", "--global", "-y")
        self.home_cr("mcp", "remove", "docs", "-y")
        self.assertNotIn("docs", self.toml("local/config.toml").get("mcp", {}))
        self.assertEqual(self.toml("local/profiles/backend-template/profile.toml")["mcp"], [])
        r = self.home_cr("mcp", "check", "playwrigth", ok=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("did you mean playwright?", r.stderr)

    def test_status_and_lists_as_json(self):
        self.cr("install", "claude", "frontend-template", "-x", "design-taste-frontend")
        st = json.loads(self.cr("status", "--json").stdout)
        self.assertEqual((st["profile"], st["agents"], st["summary"]["edited"]), ("frontend-template", ["claude"], 0))
        self.assertTrue(json.loads(self.home_cr("skill", "list", "--json").stdout))
        packs = {r["pack"] for r in json.loads(self.home_cr("vendor", "list", "--json").stdout)}
        self.assertIn("anti-slop", packs)
        self.assertEqual(json.loads(self.home_cr("kit", "list", "--json").stdout), [])

    def test_kit_build_previews_without_yes(self):
        out = self.home_cr("kit", "build", "claude", "backend-template").stdout
        self.assertIn("kits/backend-template/claude", out)
        self.assertIn("(preview) nothing written", out)
        self.assertEqual(json.loads(self.home_cr("kit", "list", "--json").stdout), [])

    def test_kit_build_one_combination(self):
        self.home_cr("kit", "build", "claude", "backend-template", "-y")
        rows = json.loads(self.home_cr("kit", "list", "--json").stdout)
        self.assertEqual([(r["profile"], r["agent"]) for r in rows], [("backend-template", "claude")])
        self.home_cr("kit", "build", "default", "-y")
        self.assertEqual(len(json.loads(self.home_cr("kit", "list", "--json").stdout)), 2)

    def test_numbered_prompt_and_wizard_pick(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self._prompts()

    def _prompts(self):
        opts = [("one", 1), (None, None), ("two", 2)]
        self.assertEqual(ui.select("Pick", opts, inp=answers("")), 1)
        self.assertEqual(ui.select("Pick", opts, inp=answers("x", "2")), 2)
        self.assertTrue(ui.confirm("Write?", inp=answers("y")))
        from callruleslib.commands.project import pick
        from callruleslib.paths import AGENTS
        agents, profile = pick(None, None, None, inp=answers(str(AGENTS.index("claude") + 1), "3"))
        self.assertEqual(agents, ["claude"])
        self.assertEqual(profile, "frontend-template")
