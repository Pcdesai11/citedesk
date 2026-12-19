from __future__ import annotations

import hashlib
import re
from pathlib import Path

from app.models import Chunk

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
FRONT_MATTER_KEYS = ("Document ID:", "Owner:", "Classification:", "Last reviewed:")


def stable_id(*parts: str) -> str:
    digest = hashlib.sha1("||".join(parts).encode("utf-8")).hexdigest()
    return digest[:16]


def read_document(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".md", ".txt", ".markdown"}:
        return path.read_text(encoding="utf-8")
    if suffix == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(pages)
    raise ValueError(f"Unsupported document type: {path}")


def extract_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        match = HEADING_RE.match(line.strip())
        if match and len(match.group(1)) == 1:
            return match.group(2).strip()
    return fallback


def split_sections(text: str) -> list[tuple[str, str]]:
    """Split markdown into (section_path, body) pairs, keeping heading context."""
    sections: list[tuple[str, str]] = []
    stack: list[tuple[int, str]] = []
    current_lines: list[str] = []
    current_path = "preamble"

    def flush() -> None:
        body = "\n".join(current_lines).strip()
        if body:
            sections.append((current_path, body))

    for raw in text.splitlines():
        match = HEADING_RE.match(raw.strip())
        if match:
            flush()
            current_lines = [raw]
            level = len(match.group(1))
            title = match.group(2).strip()
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, title))
            current_path = " > ".join(item[1] for item in stack)
        else:
            current_lines.append(raw)
    flush()
    return sections or [("document", text.strip())]


def _split_long_block(text: str, chunk_size: int, overlap: int) -> list[str]:
    text = text.strip()
    if len(text) <= chunk_size:
        return [text] if text else []

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    buf = ""
    for para in paragraphs:
        candidate = f"{buf}\n\n{para}".strip() if buf else para
        if len(candidate) <= chunk_size:
            buf = candidate
            continue
        if buf:
            chunks.append(buf)
            tail = buf[-overlap:] if overlap else ""
            buf = f"{tail}\n\n{para}".strip() if tail else para
        else:
            start = 0
            while start < len(para):
                end = min(len(para), start + chunk_size)
                chunks.append(para[start:end].strip())
                if end == len(para):
                    buf = ""
                    break
                start = max(end - overlap, start + 1)
            else:
                buf = ""
        if len(buf) > chunk_size:
            start = 0
            while start < len(buf):
                end = min(len(buf), start + chunk_size)
                chunks.append(buf[start:end].strip())
                if end == len(buf):
                    buf = ""
                    break
                start = max(end - overlap, start + 1)
    if buf:
        chunks.append(buf)
    return [c for c in chunks if c]


def chunk_document(
    *,
    path: Path,
    text: str,
    doc_id: str,
    chunk_size: int = 700,
    overlap: int = 120,
) -> list[Chunk]:
    title = extract_title(text, path.stem.replace("-", " ").title())
    chunks: list[Chunk] = []
    ordinal = 0
    for section, body in split_sections(text):
        pieces = _split_long_block(body, chunk_size=chunk_size, overlap=overlap)
        for piece in pieces:
            chunk_id = f"{doc_id}:{ordinal:04d}:{stable_id(piece)}"
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    doc_id=doc_id,
                    title=title,
                    section=section,
                    source_path=str(path.as_posix()),
                    text=piece,
                    ordinal=ordinal,
                    metadata={"chars": len(piece)},
                )
            )
            ordinal += 1
    return chunks


def discover_documents(corpus_dir: Path) -> list[Path]:
    if not corpus_dir.exists():
        return []
    files: list[Path] = []
    for path in sorted(corpus_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".md", ".txt", ".markdown", ".pdf"}:
            files.append(path)
    return files
