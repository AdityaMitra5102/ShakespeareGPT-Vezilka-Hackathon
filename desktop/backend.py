"""The one function the UI calls. Replace the placeholder body with the real pipeline.

The UI runs ``ask`` in a background thread, so it may block (network, model calls)
without freezing the window. Raise an exception to show an error in the UI.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class Answer:
    text: str
    sources: list[str] = field(default_factory=list)  # e.g. ["notes.txt (chunk 0)"]


def ask(prompt: str) -> Answer:
    # TODO: call the real pipeline here, e.g.
    #   from rag_pipeline import answer_question
    #   result = answer_question(prompt)
    #   return Answer(text=result["answer"], sources=result["sources"])
    time.sleep(1.2)  # pretend to think
    return Answer(
        text=(
            "This is a placeholder answer.\n\n"
            f"You asked: “{prompt}”\n\n"
            "Once backend.ask() is connected to the RAG pipeline, the answer from "
            "qwen4 will appear here."
        ),
        sources=["notes.txt (chunk 0)", "report.docx (chunk 0)"],
    )
