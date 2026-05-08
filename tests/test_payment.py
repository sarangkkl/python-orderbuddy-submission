from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.core.exceptions import (
    CircuitOpenError,
    PaymentPermanentError,
    PaymentTransientError,
)
from app.domains.orders.payment import CircuitBreaker, PaymentGatewayService


# --- Circuit Breaker ---


class TestCircuitBreaker:
    def test_starts_closed(self):
        cb = CircuitBreaker(failure_threshold=3)
        assert cb.state == "closed"

    def test_opens_after_threshold(self):
        cb = CircuitBreaker(failure_threshold=3)
        for _ in range(3):
            cb.record_failure()
        assert cb.state == "open"

    def test_open_raises_circuit_open_error(self):
        cb = CircuitBreaker(failure_threshold=1)
        cb.record_failure()
        with pytest.raises(CircuitOpenError):
            cb.ensure_closed()

    def test_success_resets_count(self):
        cb = CircuitBreaker(failure_threshold=3)
        cb.record_failure()
        cb.record_failure()
        cb.record_success()
        assert cb.state == "closed"
        cb.record_failure()
        assert cb.state == "closed"

    def test_half_open_after_recovery_timeout(self):
        cb = CircuitBreaker(failure_threshold=1, recovery_timeout=0.0)
        cb.record_failure()
        assert cb.state == "half_open"


# --- Payment Gateway Retry ---


class TestPaymentGatewayRetry:
    @pytest.mark.asyncio
    async def test_successful_charge(self):
        service = PaymentGatewayService(
            base_url="https://fake.api", circuit_breaker=CircuitBreaker()
        )
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"transaction_id": "txn_123"}

        with patch(
            "httpx.AsyncClient.post",
            new_callable=AsyncMock,
            return_value=mock_response,
        ):
            result = await service.charge(100, "card", "key-1")
            assert result["transaction_id"] == "txn_123"

    @pytest.mark.asyncio
    async def test_retries_on_503_then_succeeds(self):
        service = PaymentGatewayService(
            base_url="https://fake.api", circuit_breaker=CircuitBreaker()
        )
        fail_resp = MagicMock(status_code=503)
        ok_resp = MagicMock(status_code=200)
        ok_resp.json.return_value = {"transaction_id": "txn_456"}

        call_count = 0

        async def side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                return fail_resp
            return ok_resp

        with patch(
            "httpx.AsyncClient.post",
            new_callable=AsyncMock,
            side_effect=side_effect,
        ):
            result = await service.charge(100, "card", "key-2")
            assert result["transaction_id"] == "txn_456"
            assert call_count == 3

    @pytest.mark.asyncio
    async def test_no_retry_on_400(self):
        service = PaymentGatewayService(
            base_url="https://fake.api", circuit_breaker=CircuitBreaker()
        )
        fail_resp = MagicMock(status_code=400)

        with patch(
            "httpx.AsyncClient.post",
            new_callable=AsyncMock,
            return_value=fail_resp,
        ):
            with pytest.raises(PaymentPermanentError):
                await service.charge(100, "card", "key-3")

    @pytest.mark.asyncio
    async def test_retries_on_timeout(self):
        service = PaymentGatewayService(
            base_url="https://fake.api", circuit_breaker=CircuitBreaker()
        )
        ok_resp = MagicMock(status_code=200)
        ok_resp.json.return_value = {"transaction_id": "txn_789"}

        call_count = 0

        async def side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise httpx.TimeoutException("timed out")
            return ok_resp

        with patch(
            "httpx.AsyncClient.post",
            new_callable=AsyncMock,
            side_effect=side_effect,
        ):
            result = await service.charge(100, "card", "key-4")
            assert call_count == 2

    @pytest.mark.asyncio
    async def test_circuit_breaker_trips_after_repeated_failures(self):
        cb = CircuitBreaker(failure_threshold=2, recovery_timeout=60)
        service = PaymentGatewayService(
            base_url="https://fake.api",
            circuit_breaker=cb,
        )
        fail_resp = MagicMock(status_code=503)

        with patch(
            "httpx.AsyncClient.post",
            new_callable=AsyncMock,
            return_value=fail_resp,
        ):
            with pytest.raises(PaymentTransientError):
                await service.charge(100, "card", "key-5")
            with pytest.raises(PaymentTransientError):
                await service.charge(100, "card", "key-6")

        # Circuit is now open — should fail immediately without HTTP call
        with pytest.raises(CircuitOpenError):
            await service.charge(100, "card", "key-7")
