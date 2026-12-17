import sys
import unittest

from support import ROOT, Base

sys.path.insert(0, str(ROOT / "bin"))
from callruleslib.cursor import cursor_rule  # noqa: E402
from callruleslib.manifest import Rule, expand_braces, split_globs  # noqa: E402

NEW = '---\ndescription: Code\nscope: glob\nglobs:\n  - "**/*.{ts,tsx}"\n  - "src/**/*.py"\n---\n\n# Change\n\n- x\n'
OLD = "---\ndescription: Code\nglobs: **/*.ts,**/*.{py,go}\nalwaysApply: false\n---\n\n# Change\n"


class RulesFormat(Base):
    def test_scope_and_list_globs(self):
        r = Rule("20-x", NEW)
        self.assertFalse(r.always)
        self.assertEqual(r.globs, ["**/*.{ts,tsx}", "src/**/*.py"])
        self.assertTrue(Rule("00-x", "---\ndescription: d\nscope: always\n---\n\n# A\n").always)

    def test_legacy_format_still_reads(self):
        r = Rule("20-x", OLD)
        self.assertEqual(r.globs, ["**/*.ts", "**/*.{py,go}"])
        self.assertTrue(Rule("00-x", "---\ndescription: d\nalwaysApply: true\n---\n\n# A\n").always)

    def test_braces(self):
        self.assertEqual(split_globs("a/*.{x,y},b"), ["a/*.{x,y}", "b"])
        self.assertEqual(expand_braces("**/*.{ts,tsx}"), ["**/*.ts", "**/*.tsx"])

    def test_cursor_rule_translates_frontmatter(self):
        txt = cursor_rule(Rule("20-x", NEW))["data"].decode()
        self.assertIn("globs: **/*.ts,**/*.tsx,src/**/*.py\nalwaysApply: false", txt)
        self.assertIn("alwaysApply: true", cursor_rule(Rule("00-x", "---\ndescription: d\nscope: always\n---\n\n# A\n"))["data"].decode())

    def test_agents_md_names_each_rule(self):
        self.cr("install", "codex")
        txt = (self.t / "AGENTS.md").read_text(encoding="utf-8")
        for h in ("# 00-main: ", "# 10-dynamic-access: ", "# 20-coding (conditional): "):
            self.assertIn(h, txt)


if __name__ == "__main__":
    unittest.main()
