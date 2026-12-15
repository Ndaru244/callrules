"""Shared fixtures. Run: python3 -m unittest discover -s tests -v"""
import hashlib, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "bin" / "callrules"
FE = ["frontend-template"]  # the 0.3 setup; a positional profile after the agent
FAST = [*FE, "-x", "design-taste-frontend"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Base(unittest.TestCase):
    home = ROOT

    def setUp(self):
        self.t = Path(tempfile.mkdtemp(prefix="callrules-test-"))

    def tearDown(self):
        shutil.rmtree(self.t, ignore_errors=True)

    def cr(self, *args, cwd=None, ok=True, write=True):
        """Run the CLI. `install` writes only with -y; tests opt in unless write=False."""
        args = list(args)
        if write and args and args[0] == "install" and "-y" not in args:
            args.append("-y")
        env = dict(os.environ, AGENTRULES_HOME=str(self.home))
        r = subprocess.run([sys.executable, str(CLI), *args], cwd=cwd or self.t, env=env,
                           capture_output=True, text=True, timeout=120)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def lock(self):
        return json.loads((self.t / ".callrules.lock").read_text(encoding="utf-8"))


class Scratch(Base):
    """Scratch AGENTRULES_HOME: copies of manifest and templates/, vendor packs symlinked."""

    def setUp(self):
        super().setUp()
        self.home = Path(tempfile.mkdtemp(prefix="callrules-home-"))
        shutil.copytree(ROOT / "templates", self.home / "templates",
                        ignore=lambda d, names: names if Path(d).name == "vendor" else [])
        for vendor in (ROOT / "templates").glob("**/skills/vendor"):
            for pack in vendor.iterdir():
                os.symlink(pack, self.home / pack.relative_to(ROOT))
        shutil.copy(ROOT / "manifest.toml", self.home)
        shutil.copytree(ROOT / "bin", self.home / "bin")

    def tearDown(self):
        super().tearDown()
        shutil.rmtree(self.home, ignore_errors=True)

    def manifest(self):
        import tomllib
        return tomllib.loads((self.home / "manifest.toml").read_text(encoding="utf-8"))
