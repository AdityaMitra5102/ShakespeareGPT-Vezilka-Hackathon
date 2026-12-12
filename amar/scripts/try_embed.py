"""Embed files and print what came out.

Runs from any folder. With no file arguments it embeds everything in amar/samples/.

    .venv/bin/python scripts/try_embed.py                             # all files in samples/
    .venv/bin/python scripts/try_embed.py ~/Downloads/some.pdf        # any file path
    .venv/bin/python scripts/try_embed.py samples/*                   # embed (calls the API)
    .venv/bin/python scripts/try_embed.py --extract-only samples/*    # text extraction only, no embedding calls
    .venv/bin/python scripts/try_embed.py --ocr-pictures samples/report.docx
    .venv/bin/python scripts/try_embed.py --query "Кога е рокот?" samples/*
    .venv/bin/python scripts/try_embed.py --out vectors samples/*     # also write vectors/<name>.zip
"""

from __future__ import annotations

import argparse
import logging
import pathlib
import sys
import time

# Make the script work from any directory: import the package from amar/ and read amar/.env.
AMAR_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AMAR_DIR))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(AMAR_DIR / ".env")

from vezilka_embed import (
    Embedder,
    Settings,
    VezilkaEmbedError,
    from_vector_bytes,
    to_vector_bytes,
)  # noqa: E402

LOCATION_KEYS = ("page", "slide", "sheet", "row_start", "row_end", "image_index")


def short(text: str, n=90) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1] + "…"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "files",
        nargs="*",
        type=pathlib.Path,
        help="files to embed (default: amar/samples/*)",
    )
    ap.add_argument(
        "--extract-only",
        action="store_true",
        help="show extracted text, skip embedding",
    )
    ap.add_argument(
        "--ocr-pictures", action="store_true", help="also OCR pictures inside docx/pptx"
    )
    ap.add_argument("--chunk-size", type=int, default=1500)
    ap.add_argument("--query", help="rank all chunks against this search query")
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        help="folder to write <name>.zip (index.faiss + chunks.jsonl)",
    )
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    if not args.files:
        args.files = sorted((AMAR_DIR / "samples").glob("*"))
        if not args.files:
            sys.exit(
                "No files given and amar/samples/ is empty. Run scripts/make_samples.py first."
            )
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(message)s",
    )

    embedder = Embedder(
        Settings.from_env(
            chunk_size=args.chunk_size, ocr_embedded_images=args.ocr_pictures
        )
    )
    everything = []

    for path in args.files:
        if path.is_dir():
            continue
        print(f"\n=== {path.name} ===")
        t0 = time.perf_counter()
        try:
            data = path.read_bytes()
            if args.extract_only:
                source_type, segments = embedder.extract(path.name, data)
                print(f"source_type={source_type}  segments={len(segments)}")
                for i, seg in enumerate(segments):
                    loc = {k: v for k, v in seg.metadata.items() if k in LOCATION_KEYS}
                    print(
                        f"  [{i}] {seg.metadata.get('extractor')} {loc} {short(seg.text)!r}"
                    )
            else:
                results = embedder.embed(path.name, data)
                everything += results
                if results:
                    m = results[0].metadata
                    print(
                        f"source_type={m['source_type']}  chunks={len(results)}  dim={m['embedding_dim']}"
                        f"  document_id={m['document_id'][:12]}…"
                    )
                else:
                    print("no text found -> 0 chunks")
                for r in results:
                    loc = {k: v for k, v in r.metadata.items() if k in LOCATION_KEYS}
                    print(
                        f"  #{r.chunk_index} {r.metadata['extractor']} {loc} "
                        f"vec[:3]={[round(x, 3) for x in r.vector[:3]]} {short(r.text)!r}"
                    )
                if args.out:
                    blob = to_vector_bytes(results)
                    args.out.mkdir(parents=True, exist_ok=True)
                    target = args.out / f"{path.stem}.zip"
                    target.write_bytes(blob)
                    bundle = from_vector_bytes(blob)
                    print(
                        f"  -> {target}  ({len(blob):,} bytes, {len(bundle)} vectors x {bundle.index.d} dims"
                        f" + {len(bundle.chunks)} chunks)"
                    )
        except VezilkaEmbedError as exc:
            print(f"ERROR: {type(exc).__name__}: {exc}")
        print(f"({time.perf_counter() - t0:.1f}s)")

    if args.query and everything:
        q = embedder.embed_query(args.query)
        scored = sorted(
            everything, key=lambda r: -sum(a * b for a, b in zip(q, r.vector))
        )
        print(f"\n=== top matches for {args.query!r} ===")
        for r in scored[:5]:
            score = sum(a * b for a, b in zip(q, r.vector))
            print(
                f"  {score:.3f}  {r.metadata['filename']}#{r.chunk_index}  {short(r.text, 70)!r}"
            )


if __name__ == "__main__":
    main()
