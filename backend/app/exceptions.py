from typing import ClassVar


class AppError(Exception):
    status_code: ClassVar[int] = 500
    code: ClassVar[str] = "internal_error"
    default_message: ClassVar[str] = "Внутренняя ошибка сервера"

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)


class BadRequestError(AppError):
    status_code = 400
    code = "bad_request"
    default_message = "Некорректный запрос"


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"
    default_message = "Требуется авторизация"


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"
    default_message = "Доступ запрещён"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"
    default_message = "Объект не найден"


class ValidationAppError(AppError):
    status_code = 422
    code = "validation_error"
    default_message = "Ошибка валидации данных"


class InternalServerError(AppError):
    status_code = 500
    code = "internal_error"
    default_message = "Внутренняя ошибка сервера"
