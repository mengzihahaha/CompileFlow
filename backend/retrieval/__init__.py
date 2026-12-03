from .models import Citation, ChunkCreate, CorpusImportRequest, DocumentCreate, ImportedFile, SourceChunk, SourceDocument
from .retriever import tokenize
from .store import corpus_store, retrieve

# 向后兼容：暴露当前语料快照（实际检索经 corpus_store 实时进行）。
CHUNKS = corpus_store.chunks
DOCUMENTS = corpus_store.documents

__all__ = [
    "CHUNKS",
    "DOCUMENTS",
    "Citation",
    "ChunkCreate",
    "CorpusImportRequest",
    "DocumentCreate",
    "ImportedFile",
    "SourceChunk",
    "SourceDocument",
    "corpus_store",
    "retrieve",
    "tokenize",
]
