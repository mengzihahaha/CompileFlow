import base64
from io import BytesIO
from pathlib import PurePosixPath

from PIL import Image
from pydantic import BaseModel, Field, field_validator, model_validator


class MaterialPage(BaseModel):
    number: int = Field(ge=1, le=10000)
    text: str = Field(default="", max_length=16000)
    image_data_url: str | None = Field(default=None, max_length=4_000_000, repr=False)

    @field_validator("image_data_url")
    @classmethod
    def validate_image(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not value.startswith(("data:image/png;base64,", "data:image/jpeg;base64,")):
            raise ValueError("只接受上传后的 PNG 或 JPEG 图片")
        try:
            raw = base64.b64decode(value.split(",", 1)[1], validate=True)
            with Image.open(BytesIO(raw)) as image:
                if image.width * image.height > 20_000_000 or image.format not in {"PNG", "JPEG"}:
                    raise ValueError("image size/format")
                image.verify()
        except Exception as exc:
            raise ValueError("图片内容无效或尺寸过大") from exc
        return value


class StudyAttachment(BaseModel):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    name: str = Field(min_length=1, max_length=200)
    media_type: str = Field(max_length=100)
    page_count: int = Field(ge=1, le=80)
    pages: list[MaterialPage] = Field(min_length=1, max_length=80)
    notes: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("name")
    @classmethod
    def basename(cls, value: str) -> str:
        name = PurePosixPath(value.replace("\\", "/")).name
        if not name:
            raise ValueError("附件需要文件名")
        return name

    @model_validator(mode="after")
    def page_numbers_are_unique(self):
        numbers = [page.number for page in self.pages]
        if len(set(numbers)) != len(numbers) or max(numbers) > self.page_count:
            raise ValueError("附件页码重复或超出文件页数")
        return self


class AttachmentSummary(BaseModel):
    name: str
    page_count: int
    image_pages: list[int]
    processing: str
    notes: list[str] = Field(default_factory=list)
