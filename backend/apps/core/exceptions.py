"""Consistent API error envelope: {"error": {code, message, details}}."""
from rest_framework.exceptions import Throttled, ValidationError
from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    code = "error"
    message = "Request failed."
    details = None

    if isinstance(exc, ValidationError):
        code = "validation_error"
        message = "Some fields are invalid."
        details = response.data
    elif isinstance(exc, Throttled):
        code = "rate_limited"
        message = f"Too many requests. Try again in {int(exc.wait or 0)} seconds."
        details = {"retry_after": int(exc.wait or 0)}
    elif hasattr(exc, "detail"):
        detail = exc.detail
        if isinstance(detail, dict) and "detail" in detail:
            detail = detail["detail"]
        if isinstance(detail, (list, tuple)) and detail:
            detail = detail[0]
        message = str(detail)
        code = getattr(getattr(exc, "detail", None), "code", None) or code
        if code in ("error", "invalid"):
            stopwords = {"authentication": "authentication_failed"}
            code = stopwords.get(code, code)
        details = response.data

    response.data = {"error": {"code": code, "message": message, "details": details}}
    return response
