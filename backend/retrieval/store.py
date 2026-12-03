import hashlib
import json
import re
import threading
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from uuid import uuid4

from config import settings
from .corpus import CHUNKS as SEED_CHUNKS, DOCUMENTS as SEED_DOCUMENTS
from .importing import CorpusImportError, prepare_file
from .models import (
    BatchImportRequest, Citation, ImportGroup, ImportedFile,
    SourceChunk, SourceDocument, SourceFile,
)
from .retriever import build_index, score_chunk, tokenize


class CorpusStore:
    """Topic -> source file -> chunks. Old topic/chunk JSON remains readable."""

    def __init__(self, path: Path | None = None):
        self._path = path or self._default_path()
        self._lock = threading.RLock()
        self._documents: list[SourceDocument] = []
        self._chunks: list[SourceChunk] = []
        self._files: list[SourceFile] = []
        self._revision = 0
        self._document_by_id: dict[str, SourceDocument] = {}
        self._chunk_by_id: dict[str, SourceChunk] = {}
        self._file_by_id: dict[str, SourceFile] = {}
        self._index: tuple[dict[str, Counter], float, Counter] = ({}, 0.0, Counter())
        self._load()

    @staticmethod
    def _default_path() -> Path:
        return Path(settings.corpus_path) if settings.corpus_path else Path(__file__).resolve().parent.parent / "data" / "corpus.json"

    @property
    def documents(self) -> list[SourceDocument]:
        return list(self._documents)

    @property
    def chunks(self) -> list[SourceChunk]:
        return list(self._chunks)

    @property
    def files(self) -> list[SourceFile]:
        return list(self._files)

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "documents": [item.model_dump() for item in self._documents],
                "chunks": [item.model_dump() for item in self._chunks],
                "files": [item.model_dump() for item in self._files],
                "revision": self._revision,
            }

    def get_document(self, document_id: str) -> SourceDocument | None:
        return self._document_by_id.get(document_id)

    def get_chunk(self, chunk_id: str) -> SourceChunk | None:
        return self._chunk_by_id.get(chunk_id)

    def _load(self) -> None:
        if self._path.exists():
            data = json.loads(self._path.read_text(encoding="utf-8"))
            self._documents = [SourceDocument(**item) for item in data.get("documents", [])]
            self._chunks = [SourceChunk(**item) for item in data.get("chunks", [])]
            self._files = [SourceFile(**item) for item in data.get("files", [])]
            self._revision = int(data.get("revision", 0))
        else:
            self._documents = [item.model_copy(deep=True) for item in SEED_DOCUMENTS]
            self._chunks = [item.model_copy(deep=True) for item in SEED_CHUNKS]
            self._write(self._documents, self._chunks, [], 0)
        self._rebuild_maps()
        self._index = build_index(self._chunks)

    def _rebuild_maps(self):
        self._document_by_id = {item.id: item for item in self._documents}
        self._chunk_by_id = {item.id: item for item in self._chunks}
        self._file_by_id = {item.id: item for item in self._files}

    def _write(self, documents, chunks, files, revision):
        data = {
            "schema_version": 2, "revision": revision,
            "documents": [item.model_dump() for item in documents],
            "chunks": [item.model_dump() for item in chunks],
            "files": [item.model_dump() for item in files],
        }
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self._path)

    def _commit(self, documents, chunks, files):
        if len({item.id for item in chunks}) != len(chunks):
            raise CorpusImportError("片段编号冲突，未写入本批资料。", 409)
        index = build_index(chunks)
        revision = self._revision + 1
        # Build and write first. A failed disk operation must not mutate the live index.
        self._write(documents, chunks, files, revision)
        self._documents, self._chunks, self._files = documents, chunks, files
        self._revision, self._index = revision, index
        self._rebuild_maps()

    def add_document(self, document: SourceDocument) -> SourceDocument:
        with self._lock:
            if document.id in self._document_by_id:
                raise ValueError(f"主题 {document.id} 已存在")
            self._commit([*self._documents, document], self._chunks, self._files)
            return document

    def add_chunk(self, chunk: SourceChunk) -> SourceChunk:
        with self._lock:
            if chunk.source_id not in self._document_by_id:
                raise ValueError(f"主题 {chunk.source_id} 不存在")
            if chunk.id in self._chunk_by_id:
                raise ValueError(f"片段 {chunk.id} 已存在")
            self._commit(self._documents, [*self._chunks, chunk], self._files)
            return chunk

    def remove_chunk(self, chunk_id: str) -> SourceChunk:
        with self._lock:
            chunk = self._chunk_by_id.get(chunk_id)
            if chunk is None:
                raise KeyError(chunk_id)
            chunks = [item for item in self._chunks if item.id != chunk_id]
            files = [item.model_copy(update={"chunk_count": sum(c.file_id == item.id for c in chunks)}) if item.id == chunk.file_id else item for item in self._files]
            self._commit(self._documents, chunks, files)
            return chunk

    def remove_file(self, file_id: str) -> SourceFile:
        with self._lock:
            file = self._file_by_id.get(file_id)
            if file is None:
                raise KeyError(file_id)
            self._commit(self._documents, [c for c in self._chunks if c.file_id != file_id], [f for f in self._files if f.id != file_id])
            return file

    def remove_document(self, document_id: str) -> SourceDocument:
        with self._lock:
            document = self._document_by_id.get(document_id)
            if document is None:
                raise KeyError(document_id)
            self._commit(
                [d for d in self._documents if d.id != document_id],
                [c for c in self._chunks if c.source_id != document_id],
                [f for f in self._files if f.source_id != document_id],
            )
            return document

    @staticmethod
    def _locator_from_name(name: str) -> str:
        return PurePosixPath(name.replace("\\", "/")).with_suffix("").as_posix()

    def _preview_token(self, request: BatchImportRequest) -> str:
        body = request.model_dump(mode="json", exclude={"preview_token"})
        raw = json.dumps({"request": body, "revision": self._revision}, ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(raw.encode()).hexdigest()

    def _plan(self, request: BatchImportRequest):
        existing_files = {(file.source_id, file.relative_path): file for file in self._files}
        seen_paths: set[tuple[str, str]] = set()
        new_titles: set[str] = set()
        current_titles = {doc.title.strip().casefold() for doc in self._documents}
        plans = []
        counts = {key: 0 for key in ("added", "updated", "unchanged", "conflict", "empty", "needs_recognition", "chunks")}
        for group in request.groups:
            if group.mode == "existing":
                document = self.get_document(group.source_id or "")
                if document is None:
                    raise CorpusImportError("目标主题不存在或已被删除，请刷新后重新选择。", 404)
                title, source_id = document.title, document.id
            else:
                title = (group.title or "").strip()
                if not title:
                    raise CorpusImportError("新建主题需要填写名称。")
                normalized = title.casefold()
                if normalized in current_titles or normalized in new_titles:
                    raise CorpusImportError(f"已存在同名主题「{title}」，请改为选择已有主题，或使用不同的主题名称。", 409)
                new_titles.add(normalized)
                source_id = group.source_id
                if source_id and (not re.fullmatch(r"[a-z0-9-]+", source_id) or self.get_document(source_id)):
                    raise CorpusImportError("新主题编号格式不正确或已经存在。", 409)
            rows = []
            for file in group.files:
                path = file.relative_path or file.name
                key = (source_id or f"new:{group.key}", path)
                if key in seen_paths:
                    counts["conflict"] += 1
                    rows.append({"file": file, "pieces": [], "digest": "", "existing": None,
                                 "public": {"path": path, "status": "conflict", "reason": "本批文件中路径重复，已跳过", "chunks": 0,
                                            "pending_pages": file.pending_pages, "notes": file.notes}})
                    continue
                seen_paths.add(key)
                digest, pieces = prepare_file(file)
                existing = existing_files.get((source_id, path)) if source_id else None
                status, reason = "added", "新增文件"
                if not pieces:
                    status = "needs_recognition" if file.pending_pages or file.media_type == "application/pdf" else "empty"
                    reason = "没有可入库文字，需要先识别扫描页" if status == "needs_recognition" else "空文件，不创建片段"
                elif existing:
                    previous = [c for c in self._chunks if c.file_id == existing.id]
                    intact = [(c.text, c.section, c.page) for c in previous] == [(p.text, p.section, p.page) for p in pieces]
                    same_original = not (existing.original_hash and file.original_hash) or existing.original_hash == file.original_hash
                    if existing.content_hash == digest and same_original and intact:
                        status, reason = "unchanged", "相对路径与内容相同，跳过重复导入"
                    elif request.on_conflict == "replace":
                        status, reason = "updated", "替换此文件的旧片段，其他资料不受影响"
                    else:
                        status, reason = "conflict", "同路径已有不同或不完整版本；未勾选更新，保留原资料"
                counts[status] += 1
                if status in {"added", "updated"}:
                    counts["chunks"] += len(pieces)
                rows.append({"file": file, "pieces": pieces, "digest": digest, "existing": existing,
                             "public": {"path": path, "status": status, "reason": reason, "chunks": len(pieces),
                                        "pending_pages": file.pending_pages, "notes": file.notes}})
            plans.append({"group": group, "source_id": source_id, "source_title": title, "rows": rows})
        if counts["chunks"] > 5000:
            raise CorpusImportError("本批分块超过 5,000 个，请按章节或子目录分批导入。")
        return plans, counts

    @staticmethod
    def _public_groups(plans):
        return [{
            "key": plan["group"].key, "mode": plan["group"].mode,
            "source_id": plan["source_id"], "source_title": plan["source_title"],
            "files": [row["public"] for row in plan["rows"]],
        } for plan in plans]

    def preview_import(self, request: BatchImportRequest) -> dict:
        with self._lock:
            plans, counts = self._plan(request)
            return {"preview_token": self._preview_token(request), "groups": self._public_groups(plans), "counts": counts}

    def import_batch(self, request: BatchImportRequest, *, preview_token: str | None = None) -> dict:
        with self._lock:
            if preview_token is not None and preview_token != self._preview_token(request):
                raise CorpusImportError("资料或导入配置已变化，请重新预览后导入。", 409)
            plans, counts = self._plan(request)
            documents, chunks, files = list(self._documents), list(self._chunks), list(self._files)
            created_topics, chunk_ids = [], []
            now = datetime.now(timezone.utc).isoformat()
            for plan in plans:
                ready = [row for row in plan["rows"] if row["public"]["status"] in {"added", "updated"}]
                if not ready:
                    continue
                source_id = plan["source_id"]
                if plan["group"].mode == "new":
                    source_id = source_id or f"topic-{uuid4().hex[:12]}"
                    documents.append(SourceDocument(id=source_id, title=plan["source_title"], description=plan["group"].description))
                    created_topics.append(source_id)
                plan["source_id"] = source_id
                for row in ready:
                    file, digest = row["file"], row["digest"]
                    path = file.relative_path or file.name
                    file_id = row["existing"].id if row["existing"] else "file_" + hashlib.sha256(f"{source_id}\0{path}".encode()).hexdigest()[:24]
                    chunks = [c for c in chunks if c.file_id != file_id]
                    files = [f for f in files if f.id != file_id]
                    for index, piece in enumerate(row["pieces"], 1):
                        locator = self._locator_from_name(path)
                        if piece.page is not None:
                            locator += f" / 第 {piece.page} 页"
                        if piece.section:
                            locator += f" / {piece.section}"
                        chunk_id = f"{file_id}-{digest[:10]}-{index}"
                        chunks.append(SourceChunk(
                            id=chunk_id, source_id=source_id, locator=locator, text=piece.text,
                            file_id=file_id, file_path=path, section=piece.section, page=piece.page,
                        ))
                        chunk_ids.append(chunk_id)
                    files.append(SourceFile(
                        id=file_id, source_id=source_id, relative_path=path, name=file.name,
                        content_hash=digest, original_hash=file.original_hash, media_type=file.media_type,
                        page_count=file.page_count, pending_pages=file.pending_pages, notes=file.notes,
                        chunk_count=len(row["pieces"]), updated_at=now,
                    ))
            if chunk_ids:
                self._commit(documents, chunks, files)
            return {"groups": self._public_groups(plans), "counts": counts, "created_topics": created_topics,
                    "imported": len(chunk_ids), "chunk_ids": chunk_ids, "revision": self._revision}

    def import_files(self, source_id: str | None, title: str | None, files: list[ImportedFile], *, mode: str | None = None) -> dict:
        """Compatibility endpoint: an explicit existing ID never silently creates a topic."""
        group = ImportGroup(key="legacy", mode=mode or ("existing" if source_id else "new"),
                            source_id=source_id, title=title, files=files)
        result = self.import_batch(BatchImportRequest(groups=[group]))
        public = result["groups"][0]
        return {**result, "source_id": public["source_id"], "skipped": [
            row["path"] for row in public["files"] if row["status"] not in {"added", "updated"}
        ]}

    def search(self, query: str, source_ids: list[str] | None = None, limit: int = 4) -> list[Citation]:
        query_terms = tokenize(query)
        if not query_terms or limit <= 0:
            return []
        with self._lock:
            allowed = set(source_ids) if source_ids is not None else None
            chunk_terms, average_length, document_frequency = self._index
            total_chunks = len(self._chunks)
            ranked = []
            for chunk in self._chunks:
                if allowed is not None and chunk.source_id not in allowed:
                    continue
                frequencies = chunk_terms[chunk.id]
                score = score_chunk(query_terms, frequencies, sum(frequencies.values()), average_length, document_frequency, total_chunks)
                if score > 0:
                    ranked.append((score, chunk))
            ranked.sort(key=lambda item: (-item[0], item[1].id))
            return [Citation(
                id=f"cite-{chunk.id}", source=chunk.source_id, locator=chunk.locator,
                quote=chunk.text, score=round(score, 6), page=chunk.page,
                file_path=chunk.file_path, section=chunk.section,
            ) for score, chunk in ranked[:limit]]


corpus_store = CorpusStore()


def retrieve(query: str, source_ids: list[str] | None = None, limit: int = 4) -> list[Citation]:
    return corpus_store.search(query, source_ids=source_ids, limit=limit)
