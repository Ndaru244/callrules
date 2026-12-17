"""Cursor output: .cursor/rules/NN-name.mdc. Cursor takes `globs:` as one comma-separated string and `alwaysApply:`,
so the neutral source frontmatter (`scope:`, `globs:` list) is translated here and nowhere else."""
from callruleslib.manifest import expand_braces


def cursor_rule(r):
    desc = r.fm.get("description", r.name)
    head = f"description: {desc}\n"
    if r.always:
        head += "alwaysApply: true\n"
    else:
        head += f"globs: {','.join(g for x in r.globs for g in expand_braces(x))}\nalwaysApply: false\n"
    return dict(path=f".cursor/rules/{r.name}.mdc", kind="file", data=f"---\n{head}---\n\n{r.body}".encode(), src=f"rule:{r.name}")
