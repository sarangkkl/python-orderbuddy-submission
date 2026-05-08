import logging
import time

import httpx
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.core.exceptions import (
    CircuitOpenError,
    PaymentPermanentError,
    PaymentTransientError,
)

logger = logging.getLogger(__name__)


class CircuitBreaker:
    """Tracks consecutive failures and opens the circuit after a threshold."""

    def __init__(
        self, failure_threshold: int = 5, recovery_timeout: float = 30.0
    ) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._failure_count = 0
        self._last_failure_time: float | None = None
        self._state = "closed"

    @property
    def state(self) -> str:
        if self._state == "open" and self._last_failure_time is not None:
            if time.monotonic() - self._last_failure_time >= self.recovery_timeout:
                self._state = "half_open"
        return self._state

    def record_success(self) -> None:
        self._failure_count = 0
        self._state = "closed"

    def record_failure(self) -> None:
        self._failure_count += 1
        self._last_failure_time = time.monotonic()
        if self._failure_count >= self.failure_threshold:
            self._state = "open"

    def ensure_closed(self) -> None:
        if self.state == "open":
            raise CircuitOpenError()


class PaymentGatewayService:
    """Calls the payment gateway with retry and circuit breaker resilience."""

    def __init__(
        self,
        base_url: str,
        timeout: float = 5.0,
        max_retries: int = 3,
        circuit_breaker: CircuitBreaker | None = None,
    ) -> None:
        self.base_url = base_url
        self.timeout = timeout
        self.max_retries = max_retries
        self.circuit_breaker = circuit_breaker or CircuitBreaker()

    @retry(
        retry=retry_if_exception_type(PaymentTransientError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=0.5, max=10),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    async def _charge_with_retry(
        self, amount_cents: int, payment_method: str, idempotency_key: str
    ) -> dict:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/transactions",
                    json={
                        "amount": amount_cents,
                        "payment_method": payment_method,
                        "idempotency_key": idempotency_key,
                    },
                    headers={"X-Idempotency-Key": idempotency_key},
                )
            except (httpx.TimeoutException, httpx.ConnectError) as exc:
                raise PaymentTransientError(f"Gateway timeout: {exc}") from exc

            if response.status_code >= 500:
                raise PaymentTransientError(
                    f"Gateway returned {response.status_code}"
                )
            if response.status_code >= 400:
                raise PaymentPermanentError(
                    f"Payment declined: {response.status_code}"
                )
            return response.json()

    async def charge(
        self, amount_cents: int, payment_method: str, idempotency_key: str
    ) -> dict:
        """Public entry point — checks circuit breaker, then retries."""
        self.circuit_breaker.ensure_closed()
        try:
            result = await self._charge_with_retry(
                amount_cents, payment_method, idempotency_key
            )
            self.circuit_breaker.record_success()
            return result
        except PaymentPermanentError:
            raise
        except PaymentTransientError:
            self.circuit_breaker.record_failure()
            raise
