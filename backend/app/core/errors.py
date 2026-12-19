"""Business errors raised by services and mapped to HTTP in ``app.main``."""


class AppError(Exception):
    status_code = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    """Also used for other users' resources, so their existence is never revealed."""

    status_code = 404


class ConflictError(AppError):
    status_code = 409


class RuleViolationError(AppError):
    status_code = 422


class AuthenticationError(AppError):
    status_code = 401


class TooManyAttemptsError(AppError):
    status_code = 429
