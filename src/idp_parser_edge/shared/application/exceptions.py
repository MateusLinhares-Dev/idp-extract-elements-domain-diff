class ApplicationError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InvalidInputError(ApplicationError):
    pass


class NotFoundError(ApplicationError):
    pass


class ForbiddenError(ApplicationError):
    pass


class InvalidCredentialsError(ApplicationError):
    pass


class IdempotencyConflictError(ApplicationError):
    pass


class UnsupportedDocumentTypeError(ApplicationError):
    pass


class UnclassifiableDocumentError(ApplicationError):
    pass


class JobLockedError(ApplicationError):
    pass
