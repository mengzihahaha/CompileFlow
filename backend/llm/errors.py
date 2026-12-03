class LLMError(RuntimeError):
    """A safe, user-facing error. Never forward raw upstream bodies or headers."""

    def __init__(self, message: str, *, code: str = "provider_error", status_code: int = 502):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


def http_error(status: int) -> LLMError:
    descriptions = {
        400: ("invalid_request", "模型拒绝了请求。请检查模型名称、所选能力及附件格式。"),
        401: ("invalid_api_key", "服务商认证失败，请检查此连接的 API Key、接口地址及所属地域。"),
        402: ("insufficient_quota", "模型账户余额或额度不足。"),
        403: ("permission_denied", "此 Key 没有访问该模型的权限，请检查模型开通状态或地域。"),
        404: ("model_not_found", "没有找到模型或接口，请检查模型名称与 Base URL。"),
        413: ("request_too_large", "输入或附件超过服务商限制，请减少材料后重试。"),
        429: ("rate_or_quota_limit", "服务商限流或额度不足，请检查控制台或稍后重试。"),
    }
    code, message = descriptions.get(status, ("provider_unavailable", "模型服务暂时不可用，请稍后重试。"))
    return LLMError(f"{message}（HTTP {status}）", code=code, status_code=502)
