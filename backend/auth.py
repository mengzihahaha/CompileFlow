import secrets

from fastapi import Header, HTTPException

from config import settings


def require_access_token(x_access_token: str | None = Header(default=None)) -> None:
    if settings.llm_provider == "mock":
        return
    # 未配置 APP_ACCESS_TOKEN 时不启用访问控制，方便本地直接使用。
    if not settings.app_access_token:
        return
    if x_access_token is None or not secrets.compare_digest(
        x_access_token,
        settings.app_access_token,
    ):
        raise HTTPException(status_code=401, detail="Invalid access token")
