"""Render Markdown into a tkinter Text widget using text tags (no extra dependencies).

Supports what LLM answers usually contain: headings, **bold**, *italic*, `code`,
fenced code blocks, bullet and numbered lists (nested), > quotes, --- rules,
[links](url) and | tables |. <think>...</think> blocks are removed.
"""

from __future__ import annotations

import re
import sys
import tkinter as tk
import tkinter.font as tkfont
import webbrowser

MONO = (
    "Menlo"
    if sys.platform == "darwin"
    else "Consolas"
    if sys.platform == "win32"
    else "DejaVu Sans Mono"
)

INLINE = re.compile(
    r"(?P<code>`[^`\n]+`)"
    r"|(?P<bi>\*\*\*[^*\n]+\*\*\*)"
    r"|(?P<bold>\*\*[^*\n]+\*\*|(?<!\w)__[^_\n]+__(?!\w))"
    r"|(?P<italic>(?<![\w*])\*[^*\s][^*\n]*\*(?!\*)|(?<!\w)_[^_\s][^_\n]*_(?!\w))"
    r"|(?P<link>\[[^\]\n]+\]\([^)\s]+\))"
)
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
BULLET = re.compile(r"^(\s*)[-*+]\s+(.*)$")
NUMBERED = re.compile(r"^(\s*)(\d+)[.)]\s+(.*)$")
QUOTE = re.compile(r"^\s*>\s?(.*)$")
RULE = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
TABLE_SEP = re.compile(r"^:?-{2,}:?$")
THINK = re.compile(r"<think>.*?</think>\s*", re.S)

PALETTE = {
    "light": {
        "text": "#0f172a",
        "muted": "#475569",
        "code_bg": "#f1f5f9",
        "code_fg": "#be123c",
        "block_bg": "#f1f5f9",
        "link": "#1d4ed8",
        "rule": "#cbd5e1",
        "quote": "#475569",
    },
    "dark": {
        "text": "#e2e8f0",
        "muted": "#94a3b8",
        "code_bg": "#0f172a",
        "code_fg": "#fda4af",
        "block_bg": "#0f172a",
        "link": "#93c5fd",
        "rule": "#475569",
        "quote": "#94a3b8",
    },
}


def _strip_inline(s: str) -> str:
    """Remove markdown markers (for table cells, which are drawn as plain monospace)."""
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return re.sub(r"(\*\*\*|\*\*|__|`)", "", s)


class MarkdownView:
    def __init__(self, text: tk.Text, size: int = 15):
        self.t = text
        base = tkfont.nametofont("TkDefaultFont").actual()["family"]
        f = lambda **kw: tkfont.Font(family=kw.pop("family", base), **kw)  # noqa: E731
        self.fonts = {
            "body": f(size=size),
            "bold": f(size=size, weight="bold"),
            "italic": f(size=size, slant="italic"),
            "bi": f(size=size, weight="bold", slant="italic"),
            "code": f(family=MONO, size=size - 2),
            "h1": f(size=size + 9, weight="bold"),
            "h2": f(size=size + 5, weight="bold"),
            "h3": f(size=size + 2, weight="bold"),
            "small": f(size=4),
        }
        self._links = 0

    # -- styles --------------------------------------------------------------------------
    def apply_theme(self, dark: bool):
        c = PALETTE["dark" if dark else "light"]
        t, F = self.t, self.fonts
        t.configure(font=F["body"], foreground=c["text"])
        t.tag_configure(
            "body", font=F["body"], foreground=c["text"], spacing1=2, spacing3=2
        )
        t.tag_configure("bold", font=F["bold"])
        t.tag_configure("italic", font=F["italic"])
        t.tag_configure("bi", font=F["bi"])
        t.tag_configure(
            "code", font=F["code"], background=c["code_bg"], foreground=c["code_fg"]
        )
        t.tag_configure(
            "codeblock",
            font=F["code"],
            background=c["block_bg"],
            foreground=c["text"],
            lmargin1=14,
            lmargin2=14,
            rmargin=14,
            wrap="none",
            spacing1=0,
            spacing3=0,
        )
        t.tag_configure(
            "table",
            font=F["code"],
            foreground=c["text"],
            lmargin1=8,
            lmargin2=8,
            wrap="none",
        )
        t.tag_configure(
            "tablehead",
            font=tkfont.Font(
                family=MONO, size=F["code"].actual()["size"], weight="bold"
            ),
        )
        for lvl in ("h1", "h2", "h3"):
            t.tag_configure(
                lvl, font=F[lvl], foreground=c["text"], spacing1=12, spacing3=6
            )
        for name, size in (("h4", "bold"), ("h5", "bold"), ("h6", "bold")):
            t.tag_configure(
                name, font=F[size], foreground=c["text"], spacing1=8, spacing3=4
            )
        t.tag_configure(
            "quote", foreground=c["quote"], font=F["italic"], lmargin1=18, lmargin2=18
        )
        t.tag_configure("rule", font=F["small"], foreground=c["rule"], justify="center")
        t.tag_configure("link", foreground=c["link"], underline=True)
        t.tag_configure("muted", foreground=c["muted"])
        for lvl in range(6):
            indent = 6 + lvl * 22
            t.tag_configure(
                f"li{lvl}",
                lmargin1=indent,
                lmargin2=indent + 20,
                spacing1=1,
                spacing3=1,
            )
        t.tag_raise("code")
        t.tag_raise("link")

    # -- rendering ---------------------------------------------------------------------------
    def render(self, md: str):
        t = self.t
        for tag in t.tag_names():
            if tag.startswith("link-"):
                t.tag_delete(tag)
        t.delete("1.0", "end")
        self._links = 0

        lines = THINK.sub("", md).strip().replace("\r\n", "\n").split("\n")
        i, in_code, blank = 0, False, False
        while i < len(lines):
            line = lines[i]
            if line.strip().startswith("```"):
                in_code = not in_code
                i += 1
                continue
            if in_code:
                t.insert("end", line + "\n", "codeblock")
                i += 1
                continue
            if not line.strip():
                if not blank:
                    t.insert("end", "\n", "body")
                blank = True
                i += 1
                continue
            blank = False

            if line.lstrip().startswith("|"):
                rows = []
                while i < len(lines) and lines[i].lstrip().startswith("|"):
                    rows.append(lines[i])
                    i += 1
                self._table(rows)
                continue

            if m := HEADING.match(line):
                level = len(m.group(1))
                self._inline(m.group(2), (f"h{level}",))
            elif RULE.match(line):
                t.insert("end", "─" * 60, ("rule",))
            elif m := QUOTE.match(line):
                self._inline("▍ " + m.group(1), ("quote",))
            elif m := BULLET.match(line):
                lvl = min(len(m.group(1).expandtabs(4)) // 2, 5)
                bullet = "•◦▪"[lvl % 3]
                self._inline(f"{bullet}  {m.group(2)}", ("body", f"li{lvl}"))
            elif m := NUMBERED.match(line):
                lvl = min(len(m.group(1).expandtabs(4)) // 3, 5)
                self._inline(f"{m.group(2)}.  {m.group(3)}", ("body", f"li{lvl}"))
            else:
                self._inline(line.strip(), ("body",))
            t.insert("end", "\n")
            i += 1

        # Trim trailing blank lines.
        while t.get("end-2c", "end-1c") == "\n":
            t.delete("end-2c", "end-1c")

    def _inline(self, text: str, base: tuple[str, ...]):
        pos = 0
        for m in INLINE.finditer(text):
            if m.start() > pos:
                self.t.insert("end", text[pos : m.start()], base)
            kind, s = m.lastgroup, m.group()
            if kind == "code":
                self.t.insert("end", s[1:-1], base + ("code",))
            elif kind == "bi":
                self.t.insert("end", s[3:-3], base + ("bi",))
            elif kind == "bold":
                self.t.insert("end", s[2:-2], base + ("bold",))
            elif kind == "italic":
                self.t.insert("end", s[1:-1], base + ("italic",))
            elif kind == "link":
                label, url = re.match(r"\[([^\]]+)\]\(([^)]+)\)", s).groups()
                tag = f"link-{self._links}"
                self._links += 1
                self.t.insert("end", label, base + ("link", tag))
                self.t.tag_bind(tag, "<Button-1>", lambda e, u=url: webbrowser.open(u))
                self.t.tag_bind(
                    tag, "<Enter>", lambda e: self.t.configure(cursor="hand2")
                )
                self.t.tag_bind(tag, "<Leave>", lambda e: self.t.configure(cursor=""))
            pos = m.end()
        if pos < len(text):
            self.t.insert("end", text[pos:], base)

    def _table(self, raw_rows: list[str]):
        rows = []
        for r in raw_rows:
            cells = [_strip_inline(c.strip()) for c in r.strip().strip("|").split("|")]
            if all(TABLE_SEP.match(c.replace(" ", "")) for c in cells if c):
                continue
            rows.append(cells)
        if not rows:
            return
        n = max(len(r) for r in rows)
        rows = [r + [""] * (n - len(r)) for r in rows]
        widths = [max(len(r[c]) for r in rows) for c in range(n)]
        fmt = lambda r: "  ".join(cell.ljust(w) for cell, w in zip(r, widths)).rstrip()  # noqa: E731
        self.t.insert("end", fmt(rows[0]) + "\n", ("table", "tablehead"))
        self.t.insert(
            "end", "  ".join("─" * w for w in widths) + "\n", ("table", "muted")
        )
        for r in rows[1:]:
            self.t.insert("end", fmt(r) + "\n", ("table",))
