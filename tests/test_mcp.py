import json, os, shutil

from support import FAST, ROOT, Scratch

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
        self.cr("build", "--local", cwd=self.home)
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
