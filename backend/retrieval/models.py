from typing import Literal
from pathlib import PurePosixPath
import re

from pydantic import BaseModel, Field, field_validator, model_validator


class SourceDocument(BaseModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str = ""


class SourceChunk(BaseModel):
    id: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    locator: str = Field(min_length=1)
    text: str = Field(min_length=1)
    file_id: str | None = None
    file_path: str | None = None
    section: str | None = None
    page: int | None = Field(default=None, ge=1)


class SourceFile(BaseModel):
    id: str
    source_id: str
    relative_path: str
    name: str
    content_hash: str
    original_hash: str | None = None
    media_type: str = "text/plain"
    page_count: int | None = None
    pending_pages: list[int] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    chunk_count: int = Field(ge=0)
    updated_at: str


class Citation(BaseModel):
    id: str = Field(min_length=1)
    source: str = Field(min_length=1)
    locator: str = Field(min_length=1)
    quote: str = Field(min_length=1)
    score: float = Field(ge=0)
    origin: Literal["corpus", "attachment_text", "attachment_image", "attachment_recognition"] = "corpus"
    page: int | None = None
    file_path: str | None = None
    section: str | None = None


class DocumentCreate(BaseModel):
    id: str | None = Field(default=None, min_length=1, pattern=r"^[a-z0-9-]+$")
    title: str = Field(min_length=1)
    description: str = ""

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("请填写主题名称")
        return value.strip()


class ChunkCreate(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[a-z0-9-]+$")
    source_id: str = Field(min_length=1)
    locator: str = Field(min_length=1)
    text: str = Field(min_length=1)


class ImportedPage(BaseModel):
    number: int = Field(ge=1, le=80)
    text: str = Field(default="", max_length=16000)


class ImportedFile(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    text: str = Field(default="", max_length=500000)
    relative_path: str | None = Field(default=None, max_length=1000)
    pages: list[ImportedPage] = Field(default_factory=list, max_length=80)
    media_type: str = Field(default="text/plain", max_length=100)
    page_count: int | None = Field(default=None, ge=1, le=80)
    pending_pages: list[int] = Field(default_factory=list, max_length=80)
    notes: list[str] = Field(default_factory=list, max_length=20)
    original_hash: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def normalize_path(self):
        path = (self.relative_path or self.name).replace("\\", "/")
        if path.startswith("/") or re.match(r"^[A-Za-z]:", path) or ".." in path.split("/") or re.search(r"[\x00-\x1f]", path):
            raise ValueError("文件来源需要是文件夹内的相对路径")
        path = PurePosixPath(path).as_posix()
        if path in {"", "."}:
            raise ValueError("缺少有效文件路径")
        self.relative_path = path
        self.name = PurePosixPath(path).name
        numbers = [page.number for page in self.pages]
        if len(set(numbers)) != len(numbers):
            raise ValueError("PDF 页码不能重复")
        if any(not 1 <= number <= (self.page_count or 80) for number in numbers + self.pending_pages):
            raise ValueError("PDF 页码超出范围")
        return self


class CorpusImportRequest(BaseModel):
    source_id: str | None = Field(default=None, pattern=r"^[a-z0-9-]+$")
    title: str | None = None
    files: list[ImportedFile] = Field(min_length=1, max_length=500)
    mode: Literal["existing", "new"] | None = None


class ImportGroup(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    mode: Literal["existing", "new"]
    source_id: str | None = None
    title: str | None = Field(default=None, max_length=200)
    description: str = Field(default="", max_length=2000)
    files: list[ImportedFile] = Field(min_length=1, max_length=500)


class BatchImportRequest(BaseModel):
    groups: list[ImportGroup] = Field(min_length=1, max_length=100)
    on_conflict: Literal["skip", "replace"] = "skip"

    @model_validator(mode="after")
    def check_budget(self):
        files = [file for group in self.groups for file in group.files]
        if len(files) > 500 or sum(len(file.text) + sum(len(page.text) for page in file.pages) for file in files) > 3_000_000:
            raise ValueError("单批最多 500 个文件、3,000,000 字符，请按子目录分批导入")
        if len({group.key for group in self.groups}) != len(self.groups):
            raise ValueError("目录映射编号重复")
        return self


class BatchImportCommit(BatchImportRequest):
    preview_token: str | None = Field(default=None, max_length=64)
