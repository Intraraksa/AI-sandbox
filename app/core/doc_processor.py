"""
Document Processor — Parse, chunk, and prepare documents for embedding.

Supports: PDF, DOCX, TXT, MD, CSV
Chunking strategies: Recursive character, sentence-based

Flow: Upload → Parse → Clean → Chunk → Return chunks with metadata
"""

import os
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path


# ============================================================
# Data Classes
# ============================================================

@dataclass
class DocumentChunk:
    """A single chunk of a parsed document."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    content: str = ""
    metadata: dict = field(default_factory=dict)
    chunk_index: int = 0
    page_number: int | None = None
    source_file: str = ""


@dataclass
class ParsedDocument:
    """Result of parsing a document."""
    filename: str
    file_type: str
    raw_text: str
    page_count: int = 1
    word_count: int = 0
    metadata: dict = field(default_factory=dict)


# ============================================================
# Parsers
# ============================================================

def _parse_pdf(file_path: str) -> ParsedDocument:
    """Parse PDF file using PyPDF2."""
    from PyPDF2 import PdfReader

    reader = PdfReader(file_path)
    pages_text = []

    for page in reader.pages:
        text = page.extract_text() or ""
        pages_text.append(text)

    full_text = "\n\n".join(pages_text)
    filename = Path(file_path).name

    return ParsedDocument(
        filename=filename,
        file_type="pdf",
        raw_text=full_text,
        page_count=len(reader.pages),
        word_count=len(full_text.split()),
        metadata={
            "pages": len(reader.pages),
            "pdf_info": dict(reader.metadata) if reader.metadata else {},
        },
    )


def _parse_docx(file_path: str) -> ParsedDocument:
    """Parse DOCX file using python-docx."""
    from docx import Document

    doc = Document(file_path)
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    full_text = "\n\n".join(paragraphs)
    filename = Path(file_path).name

    return ParsedDocument(
        filename=filename,
        file_type="docx",
        raw_text=full_text,
        page_count=1,  # DOCX doesn't have explicit pages
        word_count=len(full_text.split()),
        metadata={"paragraph_count": len(paragraphs)},
    )


def _parse_text(file_path: str) -> ParsedDocument:
    """Parse plain text file (TXT, MD, CSV)."""
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        full_text = f.read()

    filename = Path(file_path).name
    ext = Path(file_path).suffix.lower().lstrip(".")

    return ParsedDocument(
        filename=filename,
        file_type=ext,
        raw_text=full_text,
        page_count=1,
        word_count=len(full_text.split()),
        metadata={"line_count": full_text.count("\n") + 1},
    )


# Parser registry
_PARSERS = {
    ".pdf": _parse_pdf,
    ".docx": _parse_docx,
    ".doc": _parse_docx,
    ".txt": _parse_text,
    ".md": _parse_text,
    ".csv": _parse_text,
    ".json": _parse_text,
}

SUPPORTED_EXTENSIONS = list(_PARSERS.keys())


# ============================================================
# Text Cleaning
# ============================================================

def clean_text(text: str) -> str:
    """Clean extracted text — normalize whitespace, remove artifacts."""
    # Normalize unicode
    text = text.replace("\x00", "")

    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Remove excessive blank lines (keep max 2)
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Normalize whitespace within lines
    lines = text.split("\n")
    cleaned_lines = []
    for line in lines:
        line = re.sub(r"[ \t]+", " ", line).strip()
        cleaned_lines.append(line)

    text = "\n".join(cleaned_lines)

    return text.strip()


# ============================================================
# Chunking Strategies
# ============================================================

def chunk_recursive(
    text: str,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    separators: list[str] | None = None,
) -> list[str]:
    """
    Recursive character text splitter.

    Tries to split on larger separators first (paragraphs → sentences → words),
    falling back to smaller ones when chunks exceed the target size.

    Similar to LangChain's RecursiveCharacterTextSplitter.
    """
    if separators is None:
        separators = ["\n\n", "\n", ". ", "! ", "? ", "; ", ", ", " ", ""]

    if len(text) <= chunk_size:
        return [text] if text.strip() else []

    # Find the best separator
    separator = separators[-1]
    for sep in separators:
        if sep in text:
            separator = sep
            break

    # Split text
    if separator:
        splits = text.split(separator)
    else:
        # Character-level split as last resort
        splits = [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]

    # Merge splits into chunks
    chunks = []
    current_chunk = ""

    for split in splits:
        piece = split if not separator else split + separator

        if len(current_chunk) + len(piece) <= chunk_size:
            current_chunk += piece
        else:
            if current_chunk.strip():
                chunks.append(current_chunk.strip())

            # Handle pieces larger than chunk_size
            if len(piece) > chunk_size:
                # Recursively split with next separator
                remaining_seps = separators[separators.index(separator) + 1 :] if separator in separators else separators[1:]
                sub_chunks = chunk_recursive(piece, chunk_size, chunk_overlap, remaining_seps)
                chunks.extend(sub_chunks)
                current_chunk = ""
            else:
                # Start new chunk with overlap
                if chunks and chunk_overlap > 0:
                    overlap_text = chunks[-1][-chunk_overlap:]
                    current_chunk = overlap_text + piece
                else:
                    current_chunk = piece

    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    return chunks


def chunk_by_sentences(
    text: str,
    sentences_per_chunk: int = 5,
    overlap_sentences: int = 1,
) -> list[str]:
    """
    Sentence-based chunking.

    Groups N sentences per chunk with optional overlap.
    Better for maintaining semantic coherence.
    """
    # Simple sentence splitting
    sentence_endings = re.compile(r"(?<=[.!?])\s+")
    sentences = sentence_endings.split(text)
    sentences = [s.strip() for s in sentences if s.strip()]

    if not sentences:
        return [text] if text.strip() else []

    chunks = []
    for i in range(0, len(sentences), sentences_per_chunk - overlap_sentences):
        chunk_sentences = sentences[i : i + sentences_per_chunk]
        chunk = " ".join(chunk_sentences)
        if chunk.strip():
            chunks.append(chunk.strip())

    return chunks


# ============================================================
# Main Document Processor
# ============================================================

class DocumentProcessor:
    """
    Main document processor.

    Flow: Parse → Clean → Chunk → Return chunks with metadata
    """

    def parse(self, file_path: str) -> ParsedDocument:
        """Parse a document file into text."""
        ext = Path(file_path).suffix.lower()

        parser = _PARSERS.get(ext)
        if not parser:
            raise ValueError(
                f"Unsupported file type: {ext}. "
                f"Supported: {', '.join(SUPPORTED_EXTENSIONS)}"
            )

        return parser(file_path)

    def chunk(
        self,
        document: ParsedDocument,
        strategy: str = "recursive",
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
    ) -> list[DocumentChunk]:
        """
        Split a parsed document into chunks.

        Args:
            document: Parsed document
            strategy: "recursive" or "sentence"
            chunk_size: Target characters per chunk
            chunk_overlap: Overlap between chunks

        Returns:
            List of DocumentChunk with metadata
        """
        # Clean text first
        clean = clean_text(document.raw_text)

        if not clean:
            return []

        # Apply chunking strategy
        if strategy == "sentence":
            text_chunks = chunk_by_sentences(clean, sentences_per_chunk=5)
        else:
            text_chunks = chunk_recursive(clean, chunk_size, chunk_overlap)

        # Create DocumentChunk objects with metadata
        chunks = []
        for i, text in enumerate(text_chunks):
            chunk = DocumentChunk(
                content=text,
                chunk_index=i,
                source_file=document.filename,
                metadata={
                    "source": document.filename,
                    "file_type": document.file_type,
                    "chunk_index": i,
                    "total_chunks": len(text_chunks),
                    "char_count": len(text),
                    "word_count": len(text.split()),
                },
            )
            chunks.append(chunk)

        return chunks

    def process(
        self,
        file_path: str,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        strategy: str = "recursive",
    ) -> tuple[ParsedDocument, list[DocumentChunk]]:
        """
        Full pipeline: Parse → Clean → Chunk.

        Returns:
            Tuple of (ParsedDocument, list[DocumentChunk])
        """
        doc = self.parse(file_path)
        chunks = self.chunk(doc, strategy=strategy, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        return doc, chunks


# Singleton
doc_processor = DocumentProcessor()
