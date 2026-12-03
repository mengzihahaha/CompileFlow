import base64
import re
import unicodedata
from io import BytesIO
from pathlib import PurePosixPath
from uuid import uuid4

from PIL import Image, ImageOps
from pypdf import PdfReader
import pypdfium2 as pdfium

from materials.models import MaterialPage, StudyAttachment


MAX_FILE_BYTES = 12 * 1024 * 1024
MAX_IMAGE_PAGES = 6
MAX_TEXT_CHARS = 60_000


class MaterialError(ValueError):
    pass


_DIGIT_NAMES = {
    "ZERO": "0", "ONE": "1", "TWO": "2", "THREE": "3", "FOUR": "4",
    "FIVE": "5", "SIX": "6", "SEVEN": "7", "EIGHT": "8", "NINE": "9",
}


def _math_alnum_table() -> dict[int, int]:
    """Map Mathematical Alphanumeric Symbols (U+1D400-U+1D7FF) back to ASCII.

    PDF math often extracts as italic letters (e.g. italic N, italic t). These
    codepoints never match the retrieval tokenizer, so formulas would otherwise
    be invisible to search. We recover the plain letter/digit via Unicode names.
    """
    table: dict[int, int] = {}
    for codepoint in range(0x1D400, 0x1D800):
        name = unicodedata.name(chr(codepoint), "")
        if not name.startswith("MATHEMATICAL"):
            continue
        parts = name.split()
        if len(parts) < 2:
            continue
        letter, case = parts[-1], parts[-2]
        if case == "CAPITAL" and len(letter) == 1 and "A" <= letter <= "Z":
            table[codepoint] = ord(letter)
        elif case == "SMALL" and len(letter) == 1 and "A" <= letter <= "Z":
            table[codepoint] = ord(letter.lower())
        elif case == "DIGIT" and letter in _DIGIT_NAMES:
            table[codepoint] = ord(_DIGIT_NAMES[letter])
    return table


_MATH_ALNUM_TABLE = _math_alnum_table()

_TERMINAL_PUNCT = "。！？；：.!?;:，,、"
_BULLET_START = "•·◦▪●"


def _is_cjk(ch: str) -> bool:
    return "\u3400" <= ch <= "\u9fff"


def _clean_pdf_text(text: str) -> str:
    """Normalize extracted PDF text so it can be indexed and read reliably.

    Handles three common extraction artifacts:
    1. math italic/bold letters and digits -> ASCII;
    2. intra-sentence line wraps (中文直接拼接，英文按词边界/连字符合并);
    3. stray whitespace and full-width spaces.
    """
    if not text:
        return ""
    text = text.translate(_MATH_ALNUM_TABLE)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    merged: list[str] = []
    prev_trailing_space = False
    for raw_line in lines:
        trailing_space = raw_line.endswith(" ")
        line = raw_line.strip()
        if not line:
            if merged and merged[-1]:
                merged.append("")
            prev_trailing_space = False
            continue
        if not merged or not merged[-1]:
            merged.append(line)
            prev_trailing_space = trailing_space
            continue
        prev = merged[-1]
        prev_end = prev[-1]
        cur_start = line[0]
        if prev_end in _TERMINAL_PUNCT:
            merged.append(line)
        elif cur_start in _BULLET_START:
            merged.append(line)
        elif _is_cjk(prev_end) and _is_cjk(cur_start):
            merged[-1] = prev + line
        elif prev_end == "-":
            merged[-1] = prev[:-1] + line
        elif prev_end.isalnum() and cur_start.isalnum():
            merged[-1] = prev + (" " if prev_trailing_space else "") + line
        else:
            merged[-1] = prev + " " + line
        prev_trailing_space = trailing_space
    text = "\n".join(merged)
    text = re.sub(r"[ \t\u3000]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def image_url(image: Image.Image) -> str:
    if image.width * image.height > 20_000_000:
        raise MaterialError("图片像素过多，请缩小图片后上传。")
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((2000, 2000))
    out = BytesIO()
    image.save(out, format="JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii")


def selected_pages(spec: str, count: int) -> set[int]:
    if not spec.strip():
        return set(range(1, min(count, 3) + 1))
    result: set[int] = set()
    try:
        for item in spec.replace("，", ",").split(","):
            bounds = [int(n.strip()) for n in item.strip().split("-")]
            if len(bounds) == 1:
                bounds.append(bounds[0])
            if len(bounds) != 2 or not 1 <= bounds[0] <= bounds[1] <= count:
                raise ValueError()
            if bounds[1] - bounds[0] >= MAX_IMAGE_PAGES:
                raise ValueError()
            result.update(range(bounds[0], bounds[1] + 1))
        if len(result) > MAX_IMAGE_PAGES:
            raise ValueError()
    except ValueError as exc:
        raise MaterialError(f"页码需在 1–{count} 内，例如 1,3-5；每个文件最多选 {MAX_IMAGE_PAGES} 页图片。") from exc
    return result


def prepare_material(name: str, data: bytes, *, include_images: bool = False, page_spec: str = "") -> StudyAttachment:
    name = PurePosixPath(name.replace("\\", "/")).name[:200]
    suffix = PurePosixPath(name).suffix.lower()
    if not data or len(data) > MAX_FILE_BYTES:
        raise MaterialError("文件为空或超过 12 MB，请拆分后上传。")
    common = {"id": f"mat_{uuid4().hex[:16]}", "name": name}
    if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
        try:
            with Image.open(BytesIO(data)) as image:
                url = image_url(image)
        except Exception as exc:
            raise MaterialError("图片无法读取或像素过多，请使用有效的 PNG、JPEG 或 WebP 文件。") from exc
        return StudyAttachment(
            **common, media_type="image/jpeg", page_count=1,
            pages=[MaterialPage(number=1, image_data_url=url)],
            notes=["原始图片需要视觉模型理解；图片说明不等于确定性验证。"],
        )
    if suffix in {".md", ".markdown", ".txt"}:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeError as exc:
            raise MaterialError("文本文件需要 UTF-8 编码，请转换编码后重新上传。") from exc
        if not text.strip():
            raise MaterialError("文本文件没有可读内容。")
        # Keep multiple pages/sections so the per-page request limit stays bounded.
        text = text[:MAX_TEXT_CHARS]
        pages = [MaterialPage(number=i // 12000 + 1, text=text[i:i + 12000]) for i in range(0, len(text), 12000)]
        notes = ["文本按长度拆为材料段；段号不是原文页码。"]
        if len(data.decode("utf-8-sig")) > MAX_TEXT_CHARS:
            notes.append("文件较长，本次仅使用前 60,000 个字符。")
        return StudyAttachment(**common, media_type="text/plain", page_count=len(pages), pages=pages, notes=notes)
    if suffix != ".pdf":
        raise MaterialError("支持 PDF、Markdown、TXT、PNG、JPEG 和 WebP。")
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise MaterialError("暂不读取加密 PDF，请先导出未加密副本。")
        count = len(reader.pages)
        if not 1 <= count <= 80:
            raise MaterialError("每次 PDF 最多 80 页，请按章节拆分。")
        chosen = selected_pages(page_spec, count) if include_images else set()
        pages: list[MaterialPage] = []
        budget = MAX_TEXT_CHARS
        scanned: list[int] = []
        truncated = False
        for index, page in enumerate(reader.pages, 1):
            text = _clean_pdf_text(page.extract_text() or "")
            if len(text) < 25:
                scanned.append(index)
            take = min(len(text), 12000, budget)
            truncated |= take < len(text)
            pages.append(MaterialPage(number=index, text=text[:take]))
            budget -= take
        notes = ["文字按 PDF 原始页码提取。公式排版、图表与手写内容可能需要读取页面图片。"]
        if all(len(page.text.strip()) < 25 for page in pages) and not chosen:
            chosen = set(scanned[:3])
            notes.append("检测到扫描件，已附前 3 页以内的页面图片。可指定页码后重新上传。")
        elif scanned:
            notes.append("部分页面没有足够的可提取文字；需要时勾选页面图片并指定页码。")
        if chosen:
            with pdfium.PdfDocument(data) as document:
                for number in sorted(chosen):
                    page = document[number - 1]
                    try:
                        # Bound rendering BEFORE allocation, even for oversized PDF page boxes.
                        width, height = page.get_size()
                        scale = min(2, 1800 / max(width, height))
                        bitmap = page.render(scale=scale)
                        try:
                            pages[number - 1].image_data_url = image_url(bitmap.to_pil())
                        finally:
                            bitmap.close()
                    finally:
                        page.close()
            notes.append("本次附页面图片：" + ", ".join(map(str, sorted(chosen))) + "。其余页仅使用提取文字。")
        if truncated:
            notes.append("本次文字已按单页 12,000 字符、文件 60,000 字符限制截取，请按章节上传以免漏读。")
        return StudyAttachment(**common, media_type="application/pdf", page_count=count, pages=pages, notes=notes)
    except MaterialError:
        raise
    except Exception as exc:
        raise MaterialError("PDF 无法解析，请确认文件完整，或导出页面图片后上传。") from exc
