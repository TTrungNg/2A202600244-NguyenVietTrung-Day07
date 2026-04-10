from __future__ import annotations

import math
import re


class FixedSizeChunker:
    """
    Split text into fixed-size chunks with optional overlap.

    Rules:
        - Each chunk is at most chunk_size characters long.
        - Consecutive chunks share overlap characters.
        - The last chunk contains whatever remains.
        - If text is shorter than chunk_size, return [text].
    """

    def __init__(self, chunk_size: int = 500, overlap: int = 50) -> None:
        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk(self, text: str) -> list[str]:
        if not text:
            return []
        if len(text) <= self.chunk_size:
            return [text]

        step = self.chunk_size - self.overlap
        chunks: list[str] = []
        for start in range(0, len(text), step):
            chunk = text[start : start + self.chunk_size]
            chunks.append(chunk)
            if start + self.chunk_size >= len(text):
                break
        return chunks


class SentenceChunker:
    """
    Split text into chunks of at most max_sentences_per_chunk sentences.

    Sentence detection: split on ". ", "! ", "? " or ".\n".
    Strip extra whitespace from each chunk.
    """

    def __init__(self, max_sentences_per_chunk: int = 3) -> None:
        self.max_sentences_per_chunk = max(1, max_sentences_per_chunk)

    def chunk(self, text: str) -> list[str]:
        if not text:
            return []
        sentences = re.split(r'(?<=[\.\!\?])\s+|(?<=\.)\n', text)
        sentences = [s.strip() for s in sentences if s.strip()]

        chunks: list[str] = []
        for i in range(0, len(sentences), self.max_sentences_per_chunk):
            group = sentences[i : i + self.max_sentences_per_chunk]
            chunks.append(" ".join(group))
        return chunks


class RecursiveChunker:
    """
    Recursively split text using separators in priority order.

    Default separator priority:
        ["\n\n", "\n", ". ", " ", ""]
    """

    DEFAULT_SEPARATORS = ["\n\n", "\n", ". ", " ", ""]

    def __init__(self, separators: list[str] | None = None, chunk_size: int = 500) -> None:
        self.separators = self.DEFAULT_SEPARATORS if separators is None else list(separators)
        self.chunk_size = chunk_size

    def chunk(self, text: str) -> list[str]:
        return self._split(text, self.separators)

    def _split(self, current_text: str, remaining_separators: list[str]) -> list[str]:
        if not current_text.strip():
            return []
        if len(current_text) <= self.chunk_size:
            return [current_text.strip()]
        if not remaining_separators:
            return [current_text]

        sep = remaining_separators[0]
        rest = remaining_separators[1:]

        if sep == "":
            parts = list(current_text)
        else:
            parts = current_text.split(sep)

        result: list[str] = []
        for part in parts:
            stripped = part.strip()
            if not stripped:
                continue
            if len(stripped) <= self.chunk_size:
                result.append(stripped)
            else:
                result.extend(self._split(stripped, rest))
        return result


class ArticleChunker:
    """
    Split Vietnamese legal text by article boundaries ("Điều X.").

    Each chunk contains one full article (from "Điều X." to the next one).
    Optionally merges very short articles with the next one if they fall
    below min_chars. Returns (chunk_text, article_number) pairs via
    chunk_with_metadata(), or plain strings via chunk().

    Design rationale: Vietnamese law documents are structured by articles
    ("Điều"). Each article is a self-contained legal provision — the natural
    retrieval unit for legal Q&A. Chunking by article preserves full legal
    context and enables exact citation by article number.
    """

    ARTICLE_PATTERN = re.compile(r'(?=Điều\s+\d+[\.\:])', re.UNICODE)

    def __init__(self, min_chars: int = 50) -> None:
        self.min_chars = min_chars

    def chunk_with_metadata(self, text: str) -> list[tuple[str, str]]:
        """Return list of (chunk_text, article_number) tuples."""
        parts = self.ARTICLE_PATTERN.split(text)
        results: list[tuple[str, str]] = []

        for part in parts:
            part = part.strip()
            if not part:
                continue
            m = re.match(r'Điều\s+(\d+)', part)
            article_num = m.group(1) if m else "0"
            results.append((part, article_num))

        # Merge articles that are too short into the previous one
        merged: list[tuple[str, str]] = []
        for text_chunk, num in results:
            if merged and len(text_chunk) < self.min_chars:
                prev_text, prev_num = merged[-1]
                merged[-1] = (prev_text + "\n" + text_chunk, prev_num)
            else:
                merged.append((text_chunk, num))

        return merged

    def chunk(self, text: str) -> list[str]:
        return [t for t, _ in self.chunk_with_metadata(text)]


def _dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def compute_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """
    Compute cosine similarity between two vectors.

    cosine_similarity = dot(a, b) / (||a|| * ||b||)

    Returns 0.0 if either vector has zero magnitude.
    """
    mag_a = math.sqrt(_dot(vec_a, vec_a))
    mag_b = math.sqrt(_dot(vec_b, vec_b))
    if mag_a == 0.0 or mag_b == 0.0:
        return 0.0
    return _dot(vec_a, vec_b) / (mag_a * mag_b)


class ChunkingStrategyComparator:
    """Run all built-in chunking strategies and compare their results."""

    def compare(self, text: str, chunk_size: int = 200) -> dict:
        strategies = {
            "fixed_size": FixedSizeChunker(chunk_size=chunk_size).chunk(text),
            "by_sentences": SentenceChunker().chunk(text),
            "recursive": RecursiveChunker(chunk_size=chunk_size).chunk(text),
        }
        result = {}
        for name, chunks in strategies.items():
            lengths = [len(c) for c in chunks]
            result[name] = {
                "count": len(chunks),
                "avg_length": sum(lengths) / len(lengths) if lengths else 0.0,
                "min_length": min(lengths) if lengths else 0,
                "max_length": max(lengths) if lengths else 0,
                "chunks": chunks,
            }
        return result
