"""Pure file preparation: preserve provenance, split on headings, never write on preview."""

from dataclasses import dataclass
import hashlib
import json
import re

from retrieval.models import ImportedFile


class CorpusImportError(ValueError):
    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class Piece:
    text: str
    section: str | None
    page: int | None


def split_text(text: str, *, page: int | None = None, limit: int = 1400) -> list[Piece]:
    headings: list[tuple[int, str]] = []
    section: str | None = None
    pieces: list[Piece] = []
    paragraph: list[str] = []
    buffer = ""
    fence: str | None = None

    def flush_buffer():
        nonlocal buffer
        if buffer.strip():
            pieces.append(Piece(buffer.strip(), section, page))
        buffer = ""

    def flush_paragraph():
        nonlocal buffer
        value = "\n".join(paragraph).strip()
        paragraph.clear()
        if not value:
            return
        if len(buffer) + len(value) + 2 > limit:
            flush_buffer()
        while len(value) > limit:
            cut = value.rfind("\n", 0, limit + 1)
            if cut < limit // 2:
                cut = limit
            pieces.append(Piece(value[:cut].strip(), section, page))
            value = value[cut:].strip()
        if value:
            buffer = (buffer + "\n\n" + value).strip()

    for line in text.replace("\r\n", "\n").splitlines():
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            char = marker.group(1)[0]
            fence = None if fence == char else char if fence is None else fence
            paragraph.append(line)
            continue
        heading = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line) if fence is None else None
        if heading:
            flush_paragraph()
            flush_buffer()
            level, title = len(heading.group(1)), heading.group(2)
            headings = [(n, name) for n, name in headings if n < level] + [(level, title)]
            section = " / ".join(name for _, name in headings)
        elif not line.strip() and fence is None:
            flush_paragraph()
        else:
            paragraph.append(line)
    flush_paragraph()
    flush_buffer()
    # A heading-only note is still material; don't silently turn it into an empty file.
    if not pieces and text.strip():
        pieces = [Piece(text.strip()[i:i + limit], section, page) for i in range(0, len(text.strip()), limit)]
    return pieces


def prepare_file(file: ImportedFile) -> tuple[str, list[Piece]]:
    content = {
        "text": file.text.replace("\r\n", "\n"),
        "pages": [{"number": page.number, "text": page.text.replace("\r\n", "\n")} for page in file.pages],
        "media_type": file.media_type, "page_count": file.page_count,
        "pending_pages": sorted(set(file.pending_pages)),
    }
    digest = hashlib.sha256(json.dumps(content, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    pieces = []
    if file.pages:
        for page in file.pages:
            pieces.extend(split_text(page.text, page=page.number))
    else:
        pieces = split_text(file.text)
    return digest, pieces
