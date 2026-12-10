import os
import subprocess
import unittest

from support import ROOT, Base

@unittest.skipUnless((ROOT / "kits/claude/files").is_dir(), "run `callrules build` first")
class Kits(Base):
    def test_install_matches_kit(self):
        os.environ["CALLRULES_MERGE_LOCAL"] = "0"
        try:
            self._install_matches_kit()
        finally:
            os.environ.pop("CALLRULES_MERGE_LOCAL", None)

    def _install_matches_kit(self):
        for agent in ("cursor", "claude", "codex"):
            t = self.t / agent
            t.mkdir()
            self.cr("-a", agent, cwd=t)
            r = subprocess.run(["diff", "-rq", "--exclude=.callrules.lock", str(t), str(ROOT / "kits" / agent / "files")],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)
