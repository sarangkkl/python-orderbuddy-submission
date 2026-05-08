from unittest.mock import patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pymongo.errors import DuplicateKeyError

from app.core.exception_handlers import register_exception_handlers
from app.core.exceptions import DuplicateException, NotFoundException, ValidationException
from app.domains.orders.dependencies import get_payment_service
from app.domains.orders.payment import PaymentGatewayService

CHECKOUT_URL = "/api/v1/orders/checkout"


def _checkout_payload(**overrides) -> dict:
    data = {
        "originId": "origin_1",
        "menuId": "menu_1",
        "items": [{"menuItemId": "item_available", "quantity": 1}],
        "paymentMethod": "card",
        "customerInfo": {"name": "Alice", "phone": "1234567890"},
    }
    data.update(overrides)
    return data


class TestExceptionHandlers:
    async def test_not_found_exception_returns_404(self, client):
        with patch(
            "app.domains.orders.service.OrderService.checkout",
            side_effect=NotFoundException("Menu", "menu_123"),
        ):
            resp = await client.post(CHECKOUT_URL, json=_checkout_payload())
        assert resp.status_code == 404
        body = resp.json()
        assert body["ok"] is False
        assert "menu_123" in body["error"]

    async def test_validation_exception_returns_422(self, client):
        with patch(
            "app.domains.orders.service.OrderService.checkout",
            side_effect=ValidationException("Invalid request"),
        ):
            resp = await client.post(CHECKOUT_URL, json=_checkout_payload())
        assert resp.status_code == 422
        body = resp.json()
        assert body["ok"] is False
        assert "Invalid request" in body["error"]

    async def test_duplicate_key_error_returns_409(self, client):
        with patch(
            "app.domains.orders.service.OrderService.checkout",
            side_effect=DuplicateKeyError("Duplicate key"),
        ):
            resp = await client.post(CHECKOUT_URL, json=_checkout_payload())
        assert resp.status_code == 409
        body = resp.json()
        assert body["ok"] is False
        assert body["error"] == "Duplicate resource"

    async def test_generic_exception_returns_500(self):
        """Uses a minimal app to test generic exception handler."""
        from starlette.middleware.errors import ServerErrorMiddleware
        
        app = FastAPI()
        register_exception_handlers(app)

        @app.get("/trigger-error")
        async def _trigger():
            raise RuntimeError("unexpected crash")

        # Wrap with ServerErrorMiddleware to catch exceptions and return 500
        app.add_middleware(ServerErrorMiddleware, handler=lambda *args: None)

        async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test") as c:
            resp = await c.get("/trigger-error")
        assert resp.status_code == 500
        body = resp.json()
        assert body["ok"] is False
        assert body["error"] == "Internal server error"


class TestDuplicateException:
    def test_duplicate_exception_defaults(self):
        exc = DuplicateException()
        assert exc.message == "Resource already exists"
        assert exc.status_code == 409

    def test_duplicate_exception_custom_message(self):
        exc = DuplicateException("Order already placed")
        assert exc.message == "Order already placed"
        assert exc.status_code == 409


class TestPaymentServiceFactory:
    def test_get_payment_service_returns_configured_instance(self):
        service = get_payment_service()
        assert isinstance(service, PaymentGatewayService)
