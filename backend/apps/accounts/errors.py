from rest_framework.exceptions import APIException


class BusinessError(APIException):
    """Domain rule violation with a stable machine-readable code."""

    status_code = 400
    default_detail = "This action cannot be completed."
    default_code = "business_error"


class LockedOut(APIException):
    status_code = 429
    default_detail = "Too many failed attempts. Try again later."
    default_code = "account_locked"
