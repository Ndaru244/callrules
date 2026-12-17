import json, os, shutil

from support import FAST, ROOT, Scratch

class Mcp(Scratch):
    def test_codex_toml_indented_headers_keep_user_tables(self):
        import tomllib
        for indent in ("", "  "):
            with self.subTest(indent=indent):
                shutil.copy(ROOT / "templates/default/mcp/codebase-memory-mcp.toml", self.home / "templates/default/mcp")
                project = self.t / f"project-{len(indent)}"
                project.mkdir()
                self.cr("install", "codex", "-x", "design-taste-frontend,playwright", cwd=project)
                p = project / ".codex/config.toml"
                personal = '\n  [mcp_servers.personal]\ncommand = "personal-server"\n\n\t[projects."/my/project"]\ntrust_level = "trusted"\n'
                txt = p.read_text(encoding="utf-8").replace('[mcp_servers.codebase-memory-mcp]',
                                                           indent + '[mcp_servers."codebase-memory-mcp"]') + personal
                p.write_text(txt, encoding="utf-8")
                before = tomllib.loads(txt)
                self.set_cbm_args(["--fast", indent])
                self.cr("migrate", cwd=project)
                self.assertEqual(p.read_text(encoding="utf-8"), txt)
                self.cr("migrate", "-y", cwd=project)
                after = tomllib.loads(p.read_text(encoding="utf-8"))
                before["mcp_servers"]["codebase-memory-mcp"]["args"] = ["--fast", indent]
                self.assertEqual(after, before)
                self.assertTrue(p.read_text(encoding="utf-8").endswith(personal.lstrip("\n")))
                self.cr("install", "-x", "design-taste-frontend,playwright,codebase-memory-mcp", cwd=project)
                before["mcp_servers"].pop("codebase-memory-mcp")
                self.assertEqual(tomllib.loads(p.read_text(encoding="utf-8")), before)
                self.assertTrue(p.read_text(encoding="utf-8").endswith(personal.lstrip("\n")))

    def test_codex_toml_unsupported_layout_is_untouched(self):
        import tomllib
        self.cr("install", "codex", "-x", "design-taste-frontend,playwright")
        p = self.t / ".codex/config.toml"
        server = tomllib.loads(p.read_text(encoding="utf-8"))["mcp_servers"]["codebase-memory-mcp"]
        txt = ('mcp_servers = { codebase-memory-mcp = { command = ' + json.dumps(server["command"])
               + ', args = ' + json.dumps(server["args"]) + ' } }\n')
        p.write_text(txt, encoding="utf-8")
        tracked = self.lock()["files"][".codex/config.toml"]
        self.set_cbm_args(["--fast"])
        out = self.cr("migrate", "-y").stdout
        self.assertIn("unsupported TOML layout", out)
        self.assertEqual(p.read_text(encoding="utf-8"), txt)
        self.assertEqual(self.lock()["files"][".codex/config.toml"], tracked)

    def test_build_with_remote_mcp_in_personal_profile(self):
        mine = self.home / "local/profiles/mine"
        mine.mkdir(parents=True)
        (mine / "profile.toml").write_text('mcp = ["context7"]\ndrop = ["codebase-memory-mcp"]\n', encoding="utf-8")
        (mine / "mcp").mkdir()
        (mine / "mcp/docs.toml").write_text('url = "https://example.com/mcp"\n', encoding="utf-8")
        self.cr("kit", "build", "all", "--local", "-y", cwd=self.home)
        self.assertIn("personal kit", (self.home / "kits/README.md").read_text(encoding="utf-8"))
        for agent in ("cursor", "claude", "codex", "gemini", "antigravity", "copilot", "generic"):
            lock = json.loads((self.home / "kits/mine" / agent / "files/.callrules.lock").read_text(encoding="utf-8"))
            servers = [info["mcp"] for info in lock["files"].values() if "mcp" in info]
            self.assertEqual(len(servers), 0 if agent == "generic" else 1)
            if servers:
                self.assertEqual(list(servers[0]), ["docs"])

    def set_cbm_args(self, args):
        p = self.home / "templates/default/mcp/codebase-memory-mcp.toml"
        txt = p.read_text(encoding="utf-8").replace('command = "codebase-memory-mcp"\nargs = []',
                                    f'command = "codebase-memory-mcp"\nargs = {json.dumps(args)}')
        self.assertIn(json.dumps(args), txt)
        p.write_text(encoding="utf-8", newline="\n", data=txt)

    def servers(self, rel=".cursor/mcp.json"):
        return json.loads((self.t / rel).read_text(encoding="utf-8"))["mcpServers"]

    def test_placeholders_resolved(self):
        self.cr("install", "cursor", *FAST)
        args = self.servers()["playwright"]["args"]
        self.assertFalse(any("{" in x for x in args))
        if "--executable-path" in args:
            self.assertTrue(os.access(args[args.index("--executable-path") + 1], os.X_OK))

    def test_definition_change_updates_unedited_server(self):
        self.cr("install", "cursor", *FAST)
        self.set_cbm_args(["--fast"])
        self.assertIn("MCP update available", self.cr("install", "cursor").stdout)
        self.cr("migrate", "-y")
        self.assertEqual(self.servers()["codebase-memory-mcp"]["args"], ["--fast"])

    def test_user_edited_server_and_own_servers_kept(self):
        self.cr("install", "cursor", *FAST)
        data = json.loads((self.t / ".cursor/mcp.json").read_text(encoding="utf-8"))
        data["mcpServers"]["codebase-memory-mcp"]["args"] = ["--mine"]
        data["mcpServers"]["own"] = {"command": "x"}
        (self.t / ".cursor/mcp.json").write_text(encoding="utf-8", newline="\n", data=json.dumps(data))
        self.set_cbm_args(["--fast"])
        self.cr("install", "-x", "playwright")
        s = self.servers()
        self.assertEqual(s["codebase-memory-mcp"]["args"], ["--mine"])
        self.assertIn("own", s)
        self.assertNotIn("playwright", s)

    def test_codex_toml_update_keeps_other_content(self):
        (self.t / ".codex").mkdir()
        (self.t / ".codex/config.toml").write_text(encoding="utf-8", newline="\n", data='model = "x"\n\n[mcp_servers.own]\ncommand = "y"\n')
        self.cr("install", "codex", *FAST)
        self.set_cbm_args(["--fast"])
        self.cr("migrate", "-y")
        import tomllib
        cfg = tomllib.loads((self.t / ".codex/config.toml").read_text(encoding="utf-8"))
        self.assertEqual(cfg["model"], "x")
        self.assertEqual(cfg["mcp_servers"]["own"], {"command": "y"})
        self.assertEqual(cfg["mcp_servers"]["codebase-memory-mcp"]["args"], ["--fast"])

    def test_dropping_agent_removes_its_mcp_file(self):
        self.cr("install", "cursor", *FAST)
        self.cr("install", "claude")
        self.assertFalse((self.t / ".cursor/mcp.json").exists())
        self.assertIn("codebase-memory-mcp", self.servers(".mcp.json"))
