import time

from fastapi import APIRouter, Depends

from auth import require_access_token
from llm.catalog import model_catalog
from llm.errors import LLMError
from llm.factory import create_llm_provider
from llm.models import ModelOperation


router = APIRouter(prefix="/api/v1/models", tags=["模型设置"])


@router.get("/catalog")
async def get_catalog():
    return model_catalog()


@router.post("/test")
async def test_model(body: ModelOperation, _: None = Depends(require_access_token)):
    provider = create_llm_provider(connection=body.connection)
    started = time.perf_counter()
    response = await provider.chat([
        {"role": "user", "content": "Connection check. Reply with OK only."},
    ], thinking=False, json_output=False)
    if not response.content.strip():
        raise LLMError("模型连接成功，但没有返回可用文字。", code="empty_response")
    return {
        "ok": True, "provider": provider.provider_kind, "model": response.model,
        "latency_ms": round((time.perf_counter() - started) * 1000),
        "capabilities": provider.capabilities.model_dump(),
        "notice": "文字调用成功。图片、JSON 与其他能力仍需用相应任务验证。此测试会产生少量模型用量。",
    }


@router.post("/list")
async def list_models(body: ModelOperation, _: None = Depends(require_access_token)):
    provider = create_llm_provider(connection=body.connection)
    if provider.provider_kind == "mock":
        return {"models": ["reasoningflow-mock"]}
    return {"models": await provider.list_models()}
