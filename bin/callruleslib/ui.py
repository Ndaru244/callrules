"""Shared CLI helpers: TTY detection, prompts, "did you mean", preview/-y."""
import difflib, json, os, sys

from callruleslib.paths import die

no_input = False   # set by --no-input
NEW = object()     # menu value for "new ..."


def interactive():
    """Prompts only on a TTY (stdin and stdout), never with CI set or --no-input."""
    return not no_input and not os.environ.get("CI") and sys.stdin.isatty() and sys.stdout.isatty()


def suggest(word, choices):
    m = difflib.get_close_matches(word, [str(c) for c in choices], n=1)
    return f" (did you mean {m[0]}?)" if m else ""


def unknown(kind, word, choices):
    die(f"unknown {kind}: {word}{suggest(word, choices)}; choose: {', '.join(choices)}")


def split(s):
    return [x.strip() for x in (s or "").split(",") if x.strip()]


def preview(yes):
    """True when the command should write; otherwise print the preview note."""
    if not yes:
        print("  (preview) nothing written; run again with -y to write")
    return yes


def dump(data):
    print(json.dumps(data, indent=2, ensure_ascii=False))


def _keys():
    """Read arrow keys from the terminal: yields 'up', 'down', 'enter', 'quit', or a digit. None when unsupported."""
    if os.name == "nt":
        import msvcrt

        def read():
            ch = msvcrt.getwch()
            if ch in ("\x00", "\xe0"):
                return {"H": "up", "P": "down"}.get(msvcrt.getwch())
            return ch
        return read, lambda: None
    try:
        import termios, tty
    except ImportError:
        return None
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    tty.setcbreak(fd)

    def read():
        data = os.read(fd, 8)
        return {b"\x1b[A": "up", b"\x1bOA": "up", b"\x1b[B": "down", b"\x1bOB": "down"}.get(data, data.decode(errors="replace"))
    return read, lambda: termios.tcsetattr(fd, termios.TCSADRAIN, old)


def _vt_on():
    """Windows consoles need VT processing switched on for cursor movement."""
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if k.GetConsoleMode(h, ctypes.byref(mode)):
            k.SetConsoleMode(h, mode.value | 4)


def select(title, options, default=0, inp=None):
    """options: [(label, value)]; label None = separator. Arrow keys on a terminal, else a numbered list.
    inp: callable returning one line (tests, numbered mode). -> chosen value."""
    items = [i for i, (lab, _) in enumerate(options) if lab is not None]
    cur = items.index(default) if default in items else 0
    keys = None if inp or os.environ.get("CALLRULES_PROMPT") == "numbers" else _keys()
    if keys is None:
        return _numbered(title, options, items, cur, inp or input)
    read, restore = keys
    _vt_on()

    def draw(first):
        if not first:
            sys.stdout.write(f"\x1b[{len(options)}A")
        for i, (lab, _) in enumerate(options):
            line = "  ──────" if lab is None else (f"> {lab}" if i == items[cur] else f"  {lab}")
            sys.stdout.write(f"\r\x1b[2K{line}\n")
        sys.stdout.flush()
    print(f"{title} (arrows, Enter; q quits)")
    try:
        draw(True)
        while True:
            k = read()
            if k == "up":
                cur = (cur - 1) % len(items)
            elif k == "down":
                cur = (cur + 1) % len(items)
            elif k in ("\r", "\n"):
                return options[items[cur]][1]
            elif k in ("q", "\x03", "\x1b"):
                die("cancelled")
            elif k and k.isdigit() and 0 < int(k) <= len(items):
                cur = int(k) - 1
            draw(False)
    finally:
        restore()


def _numbered(title, options, items, cur, inp):
    print(title)
    n = 0
    for lab, _ in options:
        if lab is None:
            print("    ──────")
        else:
            n += 1
            print(f"  {n}) {lab}")
    for _ in range(3):
        try:
            ans = inp(f"Choose 1-{len(items)} [{cur + 1}]: ").strip()
        except EOFError:
            die("cancelled")
        if not ans:
            return options[items[cur]][1]
        if ans.isdigit() and 0 < int(ans) <= len(items):
            return options[items[int(ans) - 1]][1]
        print(f"  enter a number from 1 to {len(items)}")
    die("no valid choice")


def ask(text, inp=None):
    try:
        return (inp or input)(text).strip()
    except EOFError:
        die("cancelled")


def confirm(text, inp=None):
    return ask(f"{text} [y/N]: ", inp).lower() in ("y", "yes")
