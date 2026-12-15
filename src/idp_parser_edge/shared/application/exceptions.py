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
