"""ShakespeareGPT desktop app: a prompt box and an answer box.

    .venv/bin/python app.py

All logic lives in backend.ask(); this file is only the UI.
"""

from __future__ import annotations

import glob
import os
import queue
import sys
import threading
import time

# uv's standalone Python can't find its Tcl/Tk scripts from inside a venv; point it at them.
for _var, _pattern in (
    ("TCL_LIBRARY", "tcl[0-9]*.[0-9]*"),
    ("TK_LIBRARY", "tk[0-9]*.[0-9]*"),
):
    _hits = sorted(glob.glob(os.path.join(sys.base_prefix, "lib", _pattern)))
    if _hits and _var not in os.environ:
        os.environ[_var] = _hits[0]

import customtkinter as ctk  # noqa: E402

import desktop.backend as backend  # noqa: E402

try:  # works both as `python -m desktop.app` (repo root) and `python app.py` (desktop/)
    from desktop.markdown_view import MarkdownView  # noqa: E402
except ImportError:
    from markdown_view import MarkdownView  # noqa: E402

ACCENT = ("#b91c1c", "#dc2626")
ACCENT_HOVER = ("#991b1b", "#b91c1c")
MUTED = ("#64748b", "#94a3b8")
CARD = ("#ffffff", "#1e293b")
BG = ("#f1f5f9", "#0f172a")
BORDER = ("#e2e8f0", "#334155")
ERROR = ("#b91c1c", "#f87171")
PLACEHOLDER = "Ask anything about your documents… e.g. Кога е рокот за поднесување?"
SEND_KEY = "⌘↵" if sys.platform == "darwin" else "Ctrl+Enter"


class App(ctk.CTk):
    def __init__(self):
        super().__init__(fg_color=BG)
        self.title("ShakespeareGPT")
        self.geometry("780x680")
        self.minsize(560, 520)
        self._busy = False
        self._results: queue.Queue = queue.Queue()  # worker thread -> UI thread
        self._placeholder_on = False

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_header()
        self._build_prompt()
        self._build_answer()
        self._build_status()

        self._show_placeholder()  # no autofocus, so the hint stays visible until the user clicks

    # -- layout ---------------------------------------------------------------------------
    def _build_header(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 8))
        bar.grid_columnconfigure(0, weight=1)

        title = ctk.CTkFrame(bar, fg_color="transparent")
        title.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            title, text="Shakespeare", font=ctk.CTkFont(size=24, weight="bold")
        ).pack(side="left")
        ctk.CTkLabel(
            title,
            text="GPT",
            text_color=ACCENT,
            font=ctk.CTkFont(size=24, weight="bold"),
        ).pack(side="left")
        ctk.CTkLabel(
            bar,
            text="Ask questions about your team's documents",
            text_color=MUTED,
            font=ctk.CTkFont(size=13),
        ).grid(row=1, column=0, sticky="w")

        self.theme = ctk.CTkSegmentedButton(
            bar,
            values=["Light", "Dark", "System"],
            command=self._set_theme,
            selected_color=ACCENT,
            selected_hover_color=ACCENT_HOVER,
        )
        self.theme.set("System")
        self.theme.grid(row=0, column=1, rowspan=2, sticky="e")

    def _card(self, row, weight=0):
        card = ctk.CTkFrame(
            self, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER
        )
        card.grid(row=row, column=0, sticky="nsew", padx=24, pady=8)
        card.grid_columnconfigure(0, weight=1)
        return card

    def _build_prompt(self):
        card = self._card(1)
        ctk.CTkLabel(
            card, text="Question", font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(14, 4))

        self.prompt = ctk.CTkTextbox(
            card,
            height=110,
            wrap="word",
            font=ctk.CTkFont(size=15),
            border_width=1,
            border_color=BORDER,
            corner_radius=10,
        )
        self.prompt.grid(row=1, column=0, sticky="ew", padx=18)
        self.prompt.bind("<FocusIn>", lambda e: self._hide_placeholder())
        self.prompt.bind("<FocusOut>", lambda e: self._show_placeholder())
        for seq in ("<Command-Return>", "<Control-Return>"):
            self.prompt.bind(seq, self._on_send_key)

        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.grid(row=2, column=0, sticky="ew", padx=18, pady=(10, 14))
        actions.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            actions,
            text=f"{SEND_KEY} to send",
            text_color=MUTED,
            font=ctk.CTkFont(size=12),
        ).grid(row=0, column=0, sticky="w")
        self.progress = ctk.CTkProgressBar(
            actions, mode="indeterminate", width=120, progress_color=ACCENT
        )
        self.clear_btn = ctk.CTkButton(
            actions,
            text="Clear",
            width=80,
            fg_color="transparent",
            border_width=1,
            border_color=BORDER,
            text_color=("#0f172a", "#e2e8f0"),
            hover_color=BORDER,
            command=self._clear,
        )
        self.clear_btn.grid(row=0, column=3, padx=(8, 0))
        self.ask_btn = ctk.CTkButton(
            actions,
            text="Ask",
            width=110,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._send,
        )
        self.ask_btn.grid(row=0, column=4, padx=(8, 0))

    def _build_answer(self):
        card = self._card(2)
        card.grid_rowconfigure(1, weight=1)
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=18, pady=(14, 4))
        head.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            head, text="Answer", font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, sticky="w")
        self.copy_btn = ctk.CTkButton(
            head,
            text="Copy",
            width=70,
            height=26,
            fg_color="transparent",
            border_width=1,
            border_color=BORDER,
            text_color=("#0f172a", "#e2e8f0"),
            hover_color=BORDER,
            command=self._copy,
            state="disabled",
        )
        self.copy_btn.grid(row=0, column=1)

        self.answer = ctk.CTkTextbox(
            card,
            wrap="word",
            font=ctk.CTkFont(size=15),
            fg_color="transparent",
            border_width=0,
            activate_scrollbars=True,
        )
        self.answer.grid(row=1, column=0, sticky="nsew", padx=12)
        self.markdown = MarkdownView(
            self.answer._textbox
        )  # renders into CTkTextbox's inner tk.Text
        self._last_markdown: str | None = None
        self._set_answer("Your answer will appear here.", muted=True)

        self.sources = ctk.CTkLabel(
            card,
            text="",
            text_color=MUTED,
            font=ctk.CTkFont(size=12),
            anchor="w",
            justify="left",
            wraplength=680,
        )
        self.sources.grid(row=2, column=0, sticky="ew", padx=18, pady=(4, 14))

    def _build_status(self):
        self.status = ctk.CTkLabel(
            self, text="Ready", text_color=MUTED, font=ctk.CTkFont(size=12), anchor="w"
        )
        self.status.grid(row=3, column=0, sticky="ew", padx=28, pady=(0, 12))

    # -- placeholder text in the prompt box -------------------------------------------
    def _show_placeholder(self):
        if not self.prompt.get("1.0", "end").strip():
            self._placeholder_on = True
            self.prompt.insert("1.0", PLACEHOLDER)
            self.prompt.configure(text_color=MUTED)

    def _hide_placeholder(self):
        if self._placeholder_on:
            self._placeholder_on = False
            self.prompt.delete("1.0", "end")
            self.prompt.configure(text_color=("#0f172a", "#e2e8f0"))

    def _prompt_text(self) -> str:
        return "" if self._placeholder_on else self.prompt.get("1.0", "end").strip()

    # -- actions ----------------------------------------------------------------------------
    def _set_theme(self, value):
        ctk.set_appearance_mode(value.lower())
        if (
            self._last_markdown is not None
        ):  # re-colour the rendered answer for the new theme
            self.after(50, self._render_answer, self._last_markdown)

    def _on_send_key(self, _event):
        self._send()
        return "break"  # don't insert a newline

    def _send(self):
        prompt = self._prompt_text()
        if self._busy:
            return
        if not prompt:
            self.status.configure(text="Type a question first", text_color=ERROR)
            return
        self._set_busy(True)
        self._set_answer("Thinking…", muted=True)
        self.sources.configure(text="")
        started = time.perf_counter()
        threading.Thread(
            target=self._worker, args=(prompt, started), daemon=True
        ).start()
        self.after(50, self._poll_results)

    def _worker(self, prompt, started):
        # Runs in a background thread: never touch widgets here, only hand results over.
        try:
            self._results.put((self._show_result, (backend.ask(prompt), started)))
        except Exception as exc:  # noqa: BLE001 - show any backend error in the UI
            self._results.put((self._show_error, (exc,)))

    def _poll_results(self):
        try:
            handler, args = self._results.get_nowait()
        except queue.Empty:
            if self._busy:
                self.after(50, self._poll_results)
            return
        handler(*args)

    def _show_result(self, result: backend.Answer, started: float):
        self._set_busy(False)
        self._render_answer(result.text)
        self.sources.configure(
            text=("Sources: " + " · ".join(result.sources)) if result.sources else ""
        )
        self.copy_btn.configure(state="normal")
        self.status.configure(
            text=f"Answered in {time.perf_counter() - started:.1f} s", text_color=MUTED
        )

    def _show_error(self, exc: Exception):
        self._set_busy(False)
        self._set_answer(
            f"Something went wrong:\n{type(exc).__name__}: {exc}", error=True
        )
        self.status.configure(text="Error", text_color=ERROR)

    def _set_busy(self, busy: bool):
        self._busy = busy
        self.ask_btn.configure(
            state="disabled" if busy else "normal", text="Asking…" if busy else "Ask"
        )
        self.clear_btn.configure(state="disabled" if busy else "normal")
        if busy:
            self.copy_btn.configure(state="disabled")
            self.progress.grid(row=0, column=2, padx=(8, 0))
            self.progress.start()
            self.status.configure(text="Asking…", text_color=MUTED)
        else:
            self.progress.stop()
            self.progress.grid_remove()

    def _render_answer(self, markdown: str):
        self._last_markdown = markdown
        self.answer.configure(state="normal", text_color=("#0f172a", "#e2e8f0"))
        self.markdown.apply_theme(dark=ctk.get_appearance_mode() == "Dark")
        self.markdown.render(markdown)
        self.answer.configure(state="disabled")
        self.answer.yview_moveto(0)

    def _set_answer(self, text: str, muted=False, error=False):
        """Plain (non-markdown) text: placeholders, 'Thinking…', errors."""
        self._last_markdown = None
        self.answer.configure(state="normal")
        self.answer.delete("1.0", "end")
        self.answer.insert("1.0", text)
        color = ERROR if error else MUTED if muted else ("#0f172a", "#e2e8f0")
        self.answer.configure(text_color=color, state="disabled")

    def _clear(self):
        self.prompt.delete("1.0", "end")
        self._placeholder_on = False
        self._set_answer("Your answer will appear here.", muted=True)
        self.sources.configure(text="")
        self.copy_btn.configure(state="disabled")
        self.status.configure(text="Ready", text_color=MUTED)
        self.prompt.focus_set()

    def _copy(self):
        self.clipboard_clear()
        self.clipboard_append(self.answer.get("1.0", "end").strip())
        self.status.configure(text="Answer copied", text_color=MUTED)


if __name__ == "__main__":
    App().mainloop()
