from rest_framework.exceptions import APIException


class BusinessError(APIException):
    """A domain rule violation with a stable machine-readable code."""

    status_code = 400
    default_detail = "This action cannot be completed."
    default_code = "business_error"

    def __init__(self, detail=None, code=None, status_code=None):
        if status_code is not None:
            self.status_code = status_code
        super().__init__(detail=detail, code=code)


class ConflictError(BusinessError):
    status_code = 409
    default_code = "conflict"
