from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


class APIError(Exception):
    """Application-level API error with stable machine code."""

    def __init__(self, code: str, message: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def custom_exception_handler(exc, context):
    if isinstance(exc, APIError):
        return Response(
            {"error": {"code": exc.code, "message": exc.message}},
            status=exc.status_code,
        )

    response = exception_handler(exc, context)
    if response is not None:
        detail = response.data
        if isinstance(detail, dict) and "detail" in detail:
            message = str(detail["detail"])
        else:
            message = str(detail)
        code = "VALIDATION_ERROR"
        if response.status_code == status.HTTP_401_UNAUTHORIZED:
            code = "UNAUTHORIZED"
        elif response.status_code == status.HTTP_403_FORBIDDEN:
            code = "UNAUTHORIZED_ROLE"
        elif response.status_code == status.HTTP_404_NOT_FOUND:
            code = "NOT_FOUND"
        response.data = {"error": {"code": code, "message": message}}
    return response