from app.core.exceptions import NotFoundException, ValidationException
from app.domains.campaign.repository import CampaignRepository
from app.domains.menu.repository import MenuRepository
from app.domains.orders.repository import OrderRepository
from app.domains.orders.schemas import (
    CheckoutRequest,
    OrderConfirmationResponse,
)


class OrderService:
    def __init__(
        self,
        repo: OrderRepository | None = None,
        menu_repo: MenuRepository | None = None,
        campaign_repo: CampaignRepository | None = None,
    ) -> None:
        self.repo = repo or OrderRepository()
        self.menu_repo = menu_repo or MenuRepository()
        self.campaign_repo = campaign_repo or CampaignRepository()

    async def checkout(self, payload: CheckoutRequest) -> OrderConfirmationResponse:
        # Step 1: Fetch menu by menuId
        menu = await self.menu_repo.find_by_menu_id(payload.menuId)
        if not menu:
            raise NotFoundException("Menu", payload.menuId)

        # Step 2: Build lookup map
        menu_items_map = {item.id: item for item in menu.items}

        # Step 3: Validate and price each item
        calculated_order_total = 0
        priced_items = []

        for order_item in payload.items:
            menu_item = menu_items_map.get(order_item.menuItemId)
            if not menu_item:
                raise NotFoundException("MenuItem", order_item.menuItemId)

            if not menu_item.isAvailable:
                raise ValidationException(
                    f"Menu item '{order_item.menuItemId}' is not available"
                )

            item_price = menu_item.priceCents

            # Variant replaces base price
            if order_item.variantId:
                variants_map = {v.id: v for v in menu_item.variants}
                variant = variants_map.get(order_item.variantId)
                if not variant:
                    raise NotFoundException("Variant", order_item.variantId)
                item_price = variant.priceCents

            # Modifier pricing
            if order_item.modifiers:
                for req_modifier in order_item.modifiers:
                    modifiers_map = {m.id: m for m in menu_item.modifiers}
                    menu_modifier = modifiers_map.get(req_modifier.id)
                    if not menu_modifier:
                        raise NotFoundException("Modifier", req_modifier.id)

                    selected_ids = [opt.id for opt in req_modifier.options]
                    item_price += self._calculate_modifier_price(
                        menu_modifier, selected_ids
                    )

            calculated_order_total += item_price * order_item.quantity

            priced_items.append({
                "menuItemId": order_item.menuItemId,
                "quantity": order_item.quantity,
                "variantId": order_item.variantId,
                "modifiers": [m.model_dump() for m in order_item.modifiers]
                if order_item.modifiers
                else [],
                "unitPriceCents": item_price,
            })

        # Step 4: Tax
        tax_cents = round(calculated_order_total * (menu.salesTax / 100))
        total_with_tax = calculated_order_total + tax_cents

        # Step 5: Campaign discount
        discount_cents = 0
        campaign = await self.campaign_repo.find_active_campaign(
            menu.restaurantId, str(menu.locationId), payload.originId
        )
        if campaign and campaign.reward and campaign.reward.flatOffCents:
            discount_cents = min(campaign.reward.flatOffCents, total_with_tax)

        # Step 6: Final price
        final_price = max(0, total_with_tax - discount_cents)

        # Step 7: Persist order
        order = await self.repo.create(
            originId=payload.originId,
            restaurantId=menu.restaurantId,
            locationId=str(menu.locationId),
            menuId=payload.menuId,
            items=priced_items,
            paymentMethod=payload.paymentMethod.value,
            customerInfo=payload.customerInfo.model_dump(),
            status="pending",
            subtotalCents=calculated_order_total,
            taxCents=tax_cents,
            discountCents=discount_cents,
            totalPriceCents=final_price,
        )

        return OrderConfirmationResponse(
            orderId=str(order.id),
            createdAt=order.createdAt.isoformat(),
            status=order.status,
            totalPriceCents=final_price,
        )

    @staticmethod
    def _calculate_modifier_price(menu_modifier, selected_option_ids: list[str]) -> int:
        options_map = {o.id: o for o in menu_modifier.options}

        max_choices = menu_modifier.maxChoices
        if max_choices > 0:
            effective_ids = selected_option_ids[:max_choices]
        else:
            effective_ids = selected_option_ids

        total = 0
        for i, opt_id in enumerate(effective_ids):
            option = options_map.get(opt_id)

            if i < menu_modifier.freeChoices:
                if menu_modifier.freeChoices == 0:  # pragma: no cover
                    total += option.priceCents if option else 0
            else:
                if menu_modifier.extraChoicePriceCents > 0:
                    total += menu_modifier.extraChoicePriceCents
                elif option:
                    total += option.priceCents

        return total
