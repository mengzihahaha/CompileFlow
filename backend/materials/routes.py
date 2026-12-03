from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from auth import require_access_token
from materials.extract import MAX_FILE_BYTES, MaterialError, prepare_material
from materials.models import StudyAttachment


router = APIRouter(prefix="/api/v1/materials", tags=["学习附件"])


@router.post("/prepare", response_model=StudyAttachment)
async def prepare_attachment(
    file: UploadFile = File(...),
    include_images: bool = Form(False),
    pages: str = Form(""),
    _: None = Depends(require_access_token),
):
    try:
        data = await file.read(MAX_FILE_BYTES + 1)
        return await run_in_threadpool(
            prepare_material, file.filename or "material", data,
            include_images=include_images, page_spec=pages,
        )
    except MaterialError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        await file.close()
