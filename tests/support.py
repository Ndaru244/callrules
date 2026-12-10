"""Shared fixtures. Run: python3 -m unittest discover -s tests -v"""
import hashlib, json, os, shutil, subprocess, sys, tempfile, unittest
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
        """Run the CLI. A first install writes only with --apply; tests opt in."""
        args = list(args)
        subs = {"migrate", "update", "uninstall", "build", "doctor", "list", "status", "new", "vendor", "help", "-h", "--help"}
        installing = not args or args[0] not in subs
        if installing and "--apply" not in args and "-n" not in args and "--dry-run" not in args:
            args.append("--apply")
        env = dict(os.environ, AGENTRULES_HOME=str(self.home))
        r = subprocess.run([sys.executable, str(CLI), *args], cwd=cwd or self.t, env=env,
                           capture_output=True, text=True, timeout=120)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def lock(self):
        return json.loads((self.t / ".callrules.lock").read_text(encoding="utf-8"))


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
