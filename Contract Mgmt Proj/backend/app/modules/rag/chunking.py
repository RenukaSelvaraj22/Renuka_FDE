"""Text extraction (DOCX/PDF) and clause-aware chunking."""
import re
from dataclasses import dataclass
from pathlib import Path

_CLAUSE_HEADING = re.compile(r"^\s*(\d+(\.\d+)*\.?)\s+[A-Z][A-Za-z &/,-]{2,80}$")


def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        from docx import Document

        return "\n".join(p.text for p in Document(str(path)).paragraphs)
    if suffix == ".pdf":
        from pypdf import PdfReader

        return "\n".join((page.extract_text() or "") for page in PdfReader(str(path)).pages)
    return path.read_text(encoding="utf-8", errors="ignore")


@dataclass
class Chunk:
    index: int
    heading: str | None
    content: str


def chunk_text(text: str, *, max_chars: int = 900, overlap: int = 120) -> list[Chunk]:
    """Split on clause headings first (contracts are naturally clause-structured), then cap size."""
    sections: list[tuple[str | None, list[str]]] = [(None, [])]
    for line in (ln.strip() for ln in text.splitlines()):
        if not line:
            continue
        if _CLAUSE_HEADING.match(line):
            sections.append((line, []))
        else:
            sections[-1][1].append(line)

    chunks: list[Chunk] = []
    for heading, lines in sections:
        body = " ".join(lines).strip()
        if not body and not heading:
            continue
        start = 0
        while True:
            piece = body[start:start + max_chars]
            chunks.append(Chunk(len(chunks), heading, f"{heading}\n{piece}" if heading else piece))
            if start + max_chars >= len(body):
                break
            start += max_chars - overlap
    return chunks
