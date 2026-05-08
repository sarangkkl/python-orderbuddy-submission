class AppException(Exception):
    def __init__(self, message: str = "An error occurred", status_code: int = 500):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class NotFoundException(AppException):
    def __init__(self, resource: str = "Resource", identifier: str = ""):
        detail = f"{resource} not found" + (f": {identifier}" if identifier else "")
        super().__init__(message=detail, status_code=404)


class ValidationException(AppException):
    def __init__(self, message: str = "Validation error"):
        super().__init__(message=message, status_code=422)


class DuplicateException(AppException):
    def __init__(self, message: str = "Resource already exists"):
        super().__init__(message=message, status_code=409)


class PaymentGatewayError(AppException):
    def __init__(self, message: str = "Payment gateway error"):
        super().__init__(message=message, status_code=502)


class PaymentTransientError(PaymentGatewayError):
    """Retryable: timeouts, 5xx."""

    pass


class PaymentPermanentError(PaymentGatewayError):
    """Non-retryable: 4xx (bad card, declined)."""

    def __init__(self, message: str = "Payment declined"):
        super().__init__(message=message)
        self.status_code = 422


class CircuitOpenError(PaymentGatewayError):
    """Circuit breaker is open."""

    def __init__(self) -> None:
        super().__init__(message="Payment service temporarily unavailable")
        self.status_code = 503
