from app.config import get_settings
from app.domains.campaign.repository import CampaignRepository
from app.domains.menu.repository import MenuRepository
from app.domains.orders.payment import CircuitBreaker, PaymentGatewayService
from app.domains.orders.repository import OrderRepository
from app.domains.orders.service import OrderService

_circuit_breaker = CircuitBreaker()


def get_order_service() -> OrderService:
    return OrderService(
        repo=OrderRepository(),
        menu_repo=MenuRepository(),
        campaign_repo=CampaignRepository(),
    )


def get_payment_service() -> PaymentGatewayService:
    settings = get_settings()
    return PaymentGatewayService(
        base_url=settings.PAYMENT_GATEWAY_URL,
        timeout=settings.PAYMENT_GATEWAY_TIMEOUT,
        max_retries=settings.PAYMENT_RETRY_MAX_ATTEMPTS,
        circuit_breaker=_circuit_breaker,
    )
