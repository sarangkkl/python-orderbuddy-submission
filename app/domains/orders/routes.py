from fastapi import APIRouter, Depends

from app.core.responses import ApiResponse
from app.domains.orders.dependencies import get_order_service, get_payment_service
from app.domains.orders.payment import PaymentGatewayService
from app.domains.orders.schemas import (
    CheckoutRequest,
    OrderConfirmationResponse,
)
from app.domains.orders.service import OrderService

router = APIRouter()


@router.post(
    "/checkout",
    response_model=ApiResponse[OrderConfirmationResponse],
    status_code=201,
)
async def checkout(
    payload: CheckoutRequest,
    service: OrderService = Depends(get_order_service),
    payment_service: PaymentGatewayService = Depends(get_payment_service),
):
    confirmation = await service.checkout(payload)

    if payload.paymentMethod.value == "card":
        await payment_service.charge(
            amount_cents=confirmation.totalPriceCents,
            payment_method=payload.paymentMethod.value,
            idempotency_key=confirmation.orderId,
        )
        await service.repo.update_by_id(confirmation.orderId, status="confirmed")

    return ApiResponse(data=confirmation)
