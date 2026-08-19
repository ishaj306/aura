"""Build AURA's document index.

Run this once (and again whenever you add/change files in documents/):

    python ingest.py

It loads every PDF/txt/md in documents/, splits and embeds them, and saves the
searchable index to index/. After this, the search_documents tool works.
"""

from __future__ import annotations

import sys

from aura.rag import DOCS_DIR, INDEX_PATH, build_index

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def main() -> None:
    print(f"Reading documents from: {DOCS_DIR}")
    try:
        n_chunks = build_index()
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}")
        return
    print(f"Indexed {n_chunks} chunks -> {INDEX_PATH}")
    print("Done. The search_documents tool is now live.")


if __name__ == "__main__":
    main()
