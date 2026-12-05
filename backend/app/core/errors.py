class AppError(Exception):
    status_code = 400
    code = "app_error"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class UnauthorizedError(AppError):
    status_code = 401
    code = "Unauthorized"


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"


class InvalidUploadError(AppError):
    status_code = 400
    code = "invalid_upload"