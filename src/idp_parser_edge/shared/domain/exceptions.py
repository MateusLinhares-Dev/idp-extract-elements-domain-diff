class DomainError(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(self.message)

class DomainValidatorError(DomainError):
    pass

class BusinessRuleViolationError(DomainError):
    pass

class ValueObjectValidationError(DomainError):
    pass

class InvalidClassificationDescriptionError(DomainError):
    pass
