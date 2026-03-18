from fastapi import HTTPException, status


class AppException(HTTPException):
    def __init__(self, status_code: int, error_code: str, message: str, details: dict | None = None):
        self.error_code = error_code
        self.details = details or {}
        super().__init__(
            status_code=status_code,
            detail={"error_code": error_code, "message": message, "details": self.details},
        )


# Auth
class InvalidCredentials(AppException):
    def __init__(self):
        super().__init__(status.HTTP_401_UNAUTHORIZED, "INVALID_CREDENTIALS", "Email hoặc mật khẩu không đúng.")


class TokenExpired(AppException):
    def __init__(self):
        super().__init__(status.HTTP_401_UNAUTHORIZED, "TOKEN_EXPIRED", "Token đã hết hạn.")


class EmailAlreadyExists(AppException):
    def __init__(self):
        super().__init__(status.HTTP_409_CONFLICT, "EMAIL_EXISTS", "Email đã được đăng ký.")


class Forbidden(AppException):
    def __init__(self, message: str = "Bạn không có quyền thực hiện thao tác này."):
        super().__init__(status.HTTP_403_FORBIDDEN, "FORBIDDEN", message)


# Resource
class NotFound(AppException):
    def __init__(self, resource: str = "Tài nguyên"):
        super().__init__(status.HTTP_404_NOT_FOUND, "NOT_FOUND", f"{resource} không tồn tại.")


class ConflictError(AppException):
    def __init__(self, message: str):
        super().__init__(status.HTTP_409_CONFLICT, "CONFLICT", message)


# Quota
class QuotaExceeded(AppException):
    def __init__(self, resource: str, limit: int):
        super().__init__(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "QUOTA_EXCEEDED",
            f"Đã vượt giới hạn {resource}.",
            {"limit": limit},
        )


# File
class FileTooLarge(AppException):
    def __init__(self, max_mb: int, actual_mb: float):
        super().__init__(
            status.HTTP_400_BAD_REQUEST,
            "FILE_TOO_LARGE",
            f"File vượt quá kích thước tối đa cho phép ({max_mb} MB).",
            {"max_size_mb": max_mb, "actual_size_mb": actual_mb},
        )


class FileTypeNotAllowed(AppException):
    def __init__(self, file_type: str, allowed: list[str]):
        super().__init__(
            status.HTTP_400_BAD_REQUEST,
            "FILE_TYPE_NOT_ALLOWED",
            f"Loại file '.{file_type}' không được hỗ trợ.",
            {"file_type": file_type, "allowed_types": allowed},
        )


class RateLimitExceeded(AppException):
    def __init__(self, limit: int, window_seconds: int = 60):
        super().__init__(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "RATE_LIMIT_EXCEEDED",
            f"Đã vượt giới hạn {limit} requests/{window_seconds}s. Vui lòng thử lại sau.",
            {"limit": limit, "window_seconds": window_seconds},
        )
