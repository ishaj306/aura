"""RAG: give AURA the ability to research your OWN documents.

This module has the two RAG phases:

  INGESTION  (build_index)      - run once: load docs -> split -> embed -> save
  RETRIEVAL  (search_documents) - the TOOL: query -> embed -> find top chunks

The retriever is exposed as a LangChain @tool, so the Researcher agent decides
on its own when a question needs your documents versus the live web.
"""

from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document
from langchain_core.tools import tool
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .config import load_api_key

# Where your source documents live, and where the built index is persisted.
_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = _ROOT / "documents"
INDEX_PATH = _ROOT / "index" / "aura_index.json"

# Chunking knobs. 1000 chars ≈ a few paragraphs: big enough to hold a complete
# idea, small enough that a retrieved chunk is focused. The 150-char overlap
# stops a sentence that straddles a boundary from being cut in half.
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150

# How many chunks a search returns. Too few = miss context; too many = noise.
TOP_K = 4


def get_embeddings():
    """The model that turns text into vectors. Same model MUST be used for both
    ingestion and querying, or the vectors live in different spaces."""
    load_api_key()  # ensures GOOGLE_API_KEY is set
    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    return GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")


# ---------------------------------------------------------------------------
# INGESTION — run once (or whenever your documents change)
# ---------------------------------------------------------------------------


def _load_documents(docs_dir: Path) -> list[Document]:
    """Load every .pdf / .txt / .md file in the directory into Documents."""
    from langchain_community.document_loaders import PyPDFLoader, TextLoader

    docs: list[Document] = []
    for path in sorted(docs_dir.glob("**/*")):
        if path.suffix.lower() == ".pdf":
            docs.extend(PyPDFLoader(str(path)).load())
        elif path.suffix.lower() in {".txt", ".md"}:
            docs.extend(TextLoader(str(path), encoding="utf-8").load())
    return docs


def build_index(docs_dir: Path = DOCS_DIR, index_path: Path = INDEX_PATH) -> int:
    """Load -> split -> embed -> persist. Returns the number of chunks indexed."""
    docs = _load_documents(docs_dir)
    if not docs:
        raise FileNotFoundError(
            f"No .pdf/.txt/.md files found in {docs_dir}. Add documents first."
        )

    # Split long documents into overlapping chunks. The splitter tries to break
    # on paragraph/sentence boundaries before resorting to a hard character cut.
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
    )
    chunks = splitter.split_documents(docs)

    # Embed every chunk and store the vectors. (This is the API-quota-heavy step
    # — one embedding call per chunk — which is exactly why we persist the
    # result instead of redoing it on every run.)
    store = InMemoryVectorStore(get_embeddings())
    store.add_documents(chunks)

    index_path.parent.mkdir(parents=True, exist_ok=True)
    store.dump(str(index_path))
    return len(chunks)


# ---------------------------------------------------------------------------
# RETRIEVAL — the tool the agent calls at query time
# ---------------------------------------------------------------------------

# Cache the loaded store so repeated tool calls in one run don't reload from disk.
_STORE: InMemoryVectorStore | None = None


def _get_store() -> InMemoryVectorStore | None:
    global _STORE
    if _STORE is None:
        if not INDEX_PATH.exists():
            return None
        _STORE = InMemoryVectorStore.load(str(INDEX_PATH), get_embeddings())
    return _STORE


@tool
def search_documents(query: str) -> str:
    """Search AURA's private local document library (briefings, PDFs, notes).

    Use this for questions that may be answered by internal/uploaded documents
    rather than the public web. Returns the most relevant passages with their
    source file.
    """
    store = _get_store()
    if store is None:
        # No index built yet — don't stall. Tell the agent to use the web tools.
        return (
            "The local document library is empty (no index has been built). "
            "Use web_search and wikipedia_lookup to answer this question instead."
        )

    matches = store.similarity_search(query, k=TOP_K)
    if not matches:
        return (
            f"No relevant passages found in the local documents for '{query}'. "
            "Use web_search or wikipedia_lookup instead."
        )

    blocks = []
    for i, doc in enumerate(matches, 1):
        source = Path(doc.metadata.get("source", "unknown")).name
        blocks.append(f"[{i}] (from {source})\n{doc.page_content.strip()}")
    return "\n\n".join(blocks)
