import pytest

from tests.conftest import MENU_ID

CHECKOUT_URL = "/api/v1/orders/checkout"
NONEXISTENT_ID = "bbbbbbbbbbbbbbbbbbbbbbbb"


def _checkout_payload(**overrides) -> dict:
    data = {
        "originId": "origin_1",
        "menuId": str(MENU_ID),
        "items": [{"menuItemId": "item_available", "quantity": 1}],
        "paymentMethod": "card",
        "customerInfo": {"name": "Alice", "phone": "1234567890"},
    }
    data.update(overrides)
    return data


def _assert_validation_error(resp, field_path, error_type):
    """Assert a FastAPI/Pydantic 422 response contains a specific field error."""
    assert resp.status_code == 422
    body = resp.json()
    assert "detail" in body
    errors = body["detail"]
    matched = [e for e in errors if e["loc"] == field_path and e["type"] == error_type]
    assert matched, f"Expected {error_type} at {field_path}, got: {errors}"


# --- Pydantic Structural Validation (via API) ---


class TestCheckoutPydanticValidation:
    async def test_empty_items_rejected(self, client):
        resp = await client.post(CHECKOUT_URL, json=_checkout_payload(items=[]))
        _assert_validation_error(resp, ["body", "items"], "too_short")

    async def test_invalid_payment_method_rejected(self, client):
        resp = await client.post(CHECKOUT_URL, json=_checkout_payload(paymentMethod="bitcoin"))
        _assert_validation_error(resp, ["body", "paymentMethod"], "enum")

    async def test_zero_quantity_rejected(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(items=[{"menuItemId": "item_1", "quantity": 0}]),
        )
        _assert_validation_error(resp, ["body", "items", 0, "quantity"], "greater_than_equal")

    async def test_empty_menu_item_id_rejected(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(items=[{"menuItemId": "  ", "quantity": 1}]),
        )
        _assert_validation_error(resp, ["body", "items", 0, "menuItemId"], "value_error")

    async def test_empty_customer_name_rejected(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(customerInfo={"name": "  "}),
        )
        _assert_validation_error(resp, ["body", "customerInfo", "name"], "value_error")

    async def test_empty_variant_id_rejected(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                items=[{"menuItemId": "item_1", "quantity": 1, "variantId": " "}]
            ),
        )
        _assert_validation_error(resp, ["body", "items", 0, "variantId"], "value_error")

    async def test_empty_modifier_id_rejected(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                items=[{
                    "menuItemId": "item_1",
                    "quantity": 1,
                    "modifiers": [{"id": " ", "options": [{"id": "opt_1"}]}],
                }]
            ),
        )
        _assert_validation_error(
            resp, ["body", "items", 0, "modifiers", 0, "id"], "value_error"
        )

    async def test_empty_modifier_option_id_rejected(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                items=[{
                    "menuItemId": "item_1",
                    "quantity": 1,
                    "modifiers": [{"id": "mod_1", "options": [{"id": "  "}]}],
                }]
            ),
        )
        _assert_validation_error(
            resp, ["body", "items", 0, "modifiers", 0, "options", 0, "id"], "value_error"
        )

    async def test_duplicate_item_variant_rejected(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                items=[
                    {"menuItemId": "item_1", "quantity": 1, "variantId": "v1"},
                    {"menuItemId": "item_1", "quantity": 2, "variantId": "v1"},
                ]
            ),
        )
        assert resp.status_code == 422
        body = resp.json()
        assert "detail" in body
        errors = body["detail"]
        matched = [e for e in errors if e["type"] == "value_error" and "Duplicate" in e["msg"]]
        assert matched, f"Expected duplicate item error, got: {errors}"

    async def test_same_item_different_variant_allowed(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                items=[
                    {"menuItemId": "item_available", "quantity": 1, "variantId": "var_large"},
                    {"menuItemId": "item_available", "quantity": 1, "variantId": "var_small"},
                ]
            ),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["orderId"]
        assert body["data"]["status"] == "pending"


# --- Business Validation (via API) ---


class TestCheckoutBusinessValidation:
    async def test_menu_not_found(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(menuId=NONEXISTENT_ID),
        )
        assert resp.status_code == 404
        body = resp.json()
        assert body["ok"] is False
        assert "Menu" in body["error"]

    async def test_item_not_found(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(items=[{"menuItemId": "nonexistent", "quantity": 1}]),
        )
        assert resp.status_code == 404
        body = resp.json()
        assert body["ok"] is False
        assert "MenuItem" in body["error"]
        assert "nonexistent" in body["error"]

    async def test_item_not_available(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(items=[{"menuItemId": "item_unavailable", "quantity": 1}]),
        )
        assert resp.status_code == 422
        body = resp.json()
        assert body["ok"] is False
        assert "not available" in body["error"]
        assert "item_unavailable" in body["error"]

    async def test_variant_not_found(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                items=[{
                    "menuItemId": "item_available",
                    "quantity": 1,
                    "variantId": "nonexistent",
                }]
            ),
        )
        assert resp.status_code == 404
        body = resp.json()
        assert body["ok"] is False
        assert "Variant" in body["error"]
        assert "nonexistent" in body["error"]

    async def test_modifier_not_found(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                items=[{
                    "menuItemId": "item_available",
                    "quantity": 1,
                    "modifiers": [{"id": "nonexistent", "options": [{"id": "opt_cheese"}]}],
                }]
            ),
        )
        assert resp.status_code == 404
        body = resp.json()
        assert body["ok"] is False
        assert "Modifier" in body["error"]
        assert "nonexistent" in body["error"]


# --- Pricing (via API) ---


class TestCheckoutPricing:
    async def test_basic_item_price(self, client):
        # 1000 + tax round(1000 * 0.0825)=82 = 1082, discount=500, final=582
        resp = await client.post(CHECKOUT_URL, json=_checkout_payload())
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        data = body["data"]
        assert data["totalPriceCents"] == 582
        assert data["orderId"]
        assert data["status"] == "pending"
        assert data["createdAt"]

    async def test_basic_item_price_no_campaign(self, client):
        # Use origin that doesn't match any campaign: 1000+82=1082
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(originId="origin_no_campaign"),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["totalPriceCents"] == 1082

    async def test_variant_replaces_base_price(self, client):
        # var_large: 1500, tax=124, total=1624
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                originId="origin_no_campaign",
                items=[{"menuItemId": "item_available", "quantity": 1, "variantId": "var_large"}],
            ),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["totalPriceCents"] == 1624

    async def test_modifier_free_choices(self, client):
        # 1 option, freeChoices=1 -> no extra. 1000+82=1082
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                originId="origin_no_campaign",
                items=[{
                    "menuItemId": "item_available",
                    "quantity": 1,
                    "modifiers": [{"id": "mod_toppings", "options": [{"id": "opt_cheese"}]}],
                }],
            ),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["totalPriceCents"] == 1082

    async def test_modifier_paid_choices(self, client):
        # 3 options: 1st free, 2nd+3rd at 200 each = 400
        # 1000+400=1400, tax=116, total=1516
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                originId="origin_no_campaign",
                items=[{
                    "menuItemId": "item_available",
                    "quantity": 1,
                    "modifiers": [{
                        "id": "mod_toppings",
                        "options": [{"id": "opt_cheese"}, {"id": "opt_bacon"}, {"id": "opt_lettuce"}],
                    }],
                }],
            ),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["totalPriceCents"] == 1516

    async def test_modifier_max_choices_enforcement(self, client):
        # 4 options but maxChoices=3 -> 4th ignored. Same as 3 options = 1516
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                originId="origin_no_campaign",
                items=[{
                    "menuItemId": "item_available",
                    "quantity": 1,
                    "modifiers": [{
                        "id": "mod_toppings",
                        "options": [
                            {"id": "opt_cheese"}, {"id": "opt_bacon"},
                            {"id": "opt_lettuce"}, {"id": "opt_tomato"},
                        ],
                    }],
                }],
            ),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["totalPriceCents"] == 1516

    async def test_sales_tax_calculation(self, client):
        # var_small: 800, tax=round(800*0.0825)=66, total=866
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                originId="origin_no_campaign",
                items=[{"menuItemId": "item_available", "quantity": 1, "variantId": "var_small"}],
            ),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["totalPriceCents"] == 866

    async def test_campaign_discount_applied(self, client):
        # 1000+82=1082, discount=500, final=582
        resp = await client.post(CHECKOUT_URL, json=_checkout_payload())
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["totalPriceCents"] == 582

    async def test_no_campaign_full_price(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(originId="origin_no_campaign"),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["totalPriceCents"] == 1082

    async def test_discount_floor_zero(self, client, test_db):
        test_db.campaigns.delete_many({})
        test_db.campaigns.insert_one({
            "restaurantId": "rest_1",
            "locationId": "loc_1",
            "originId": "origin_1",
            "isActive": True,
            "name": "Mega Discount",
            "type": "flat",
            "reward": {"flatOffCents": 999999},
        })

        resp = await client.post(CHECKOUT_URL, json=_checkout_payload())
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["totalPriceCents"] == 0

    async def test_modifier_unlimited_choices(self, client):
        # mod_sauces: maxChoices=0 (unlimited), freeChoices=0, extraChoicePriceCents=100
        # 2 options selected, both paid at 100 each = 200
        # base 1000 + 200 = 1200, tax=round(1200*0.0825)=99, total=1299
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                originId="origin_no_campaign",
                items=[{
                    "menuItemId": "item_available",
                    "quantity": 1,
                    "modifiers": [{
                        "id": "mod_sauces",
                        "options": [{"id": "opt_ketchup"}, {"id": "opt_mustard"}],
                    }],
                }],
            ),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["totalPriceCents"] == 1299

    async def test_modifier_charges_option_price_when_no_extra_price(self, client):
        # mod_sides: maxChoices=3, freeChoices=0, extraChoicePriceCents=0
        # Falls through to option.priceCents: fries=300, coleslaw=200 = 500
        # base 1000 + 500 = 1500, tax=round(1500*0.0825)=124, total=1624
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                originId="origin_no_campaign",
                items=[{
                    "menuItemId": "item_available",
                    "quantity": 1,
                    "modifiers": [{
                        "id": "mod_sides",
                        "options": [{"id": "opt_fries"}, {"id": "opt_coleslaw"}],
                    }],
                }],
            ),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["totalPriceCents"] == 1624

    async def test_multiple_items_with_quantity(self, client):
        # 2x item_available = 2000, tax=165, total=2165
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                originId="origin_no_campaign",
                items=[{"menuItemId": "item_available", "quantity": 2}],
            ),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["totalPriceCents"] == 2165

    async def test_multiple_different_items(self, client):
        # item x1=1000 + item with var_small x1=800 = 1800, tax=148, total=1948
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(
                originId="origin_no_campaign",
                items=[
                    {"menuItemId": "item_available", "quantity": 1},
                    {"menuItemId": "item_available", "quantity": 1, "variantId": "var_small"},
                ],
            ),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["totalPriceCents"] == 1948


# --- Route Integration ---


class TestCheckoutRoute:
    async def test_checkout_returns_201(self, client):
        resp = await client.post(CHECKOUT_URL, json=_checkout_payload(originId="origin_no_campaign"))
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["orderId"]
        assert body["data"]["status"] == "pending"
        assert body["data"]["totalPriceCents"] == 1082
        assert body["data"]["createdAt"]

    async def test_empty_items_returns_422(self, client):
        resp = await client.post(CHECKOUT_URL, json=_checkout_payload(items=[]))
        _assert_validation_error(resp, ["body", "items"], "too_short")

    async def test_invalid_payment_method_returns_422(self, client):
        resp = await client.post(CHECKOUT_URL, json=_checkout_payload(paymentMethod="bitcoin"))
        _assert_validation_error(resp, ["body", "paymentMethod"], "enum")

    async def test_unavailable_item_returns_422(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(items=[{"menuItemId": "item_unavailable", "quantity": 1}]),
        )
        assert resp.status_code == 422
        body = resp.json()
        assert body["ok"] is False
        assert "not available" in body["error"]

    async def test_menu_not_found_returns_404(self, client):
        resp = await client.post(
            CHECKOUT_URL,
            json=_checkout_payload(menuId=NONEXISTENT_ID),
        )
        assert resp.status_code == 404
        body = resp.json()
        assert body["ok"] is False
        assert "Menu" in body["error"]

    async def test_missing_fields_returns_422(self, client):
        resp = await client.post(CHECKOUT_URL, json={"originId": "o1"})
        assert resp.status_code == 422
        body = resp.json()
        assert "detail" in body
        missing_fields = {tuple(e["loc"]) for e in body["detail"] if e["type"] == "missing"}
        assert ("body", "menuId") in missing_fields
        assert ("body", "items") in missing_fields
        assert ("body", "paymentMethod") in missing_fields
        assert ("body", "customerInfo") in missing_fields

    async def test_checkout_with_discount(self, client):
        resp = await client.post(CHECKOUT_URL, json=_checkout_payload())
        assert resp.status_code == 201
        body = resp.json()
        assert body["ok"] is True
        assert body["data"]["totalPriceCents"] == 582
        assert body["data"]["orderId"]
        assert body["data"]["status"] == "pending"
