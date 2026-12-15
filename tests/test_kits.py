import os
import subprocess
import unittest

from support import ROOT, Base

@unittest.skipUnless((ROOT / "kits/default/claude/files").is_dir(), "run `callrules build` first")
class Kits(Base):
    def test_install_matches_kit(self):
        os.environ["CALLRULES_MERGE_LOCAL"] = "0"
        try:
            self._install_matches_kit()
        finally:
            os.environ.pop("CALLRULES_MERGE_LOCAL", None)

    def _install_matches_kit(self):
        for profile, agent in [(p, a) for p in ("default", "frontend-template") for a in ("cursor", "claude", "codex")]:
            t = self.t / profile / agent
            t.mkdir(parents=True)
            self.cr("install", agent, profile, cwd=t)
            r = subprocess.run(["diff", "-rq", "--exclude=.callrules.lock", str(t), str(ROOT / "kits" / profile / agent / "files")],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)
