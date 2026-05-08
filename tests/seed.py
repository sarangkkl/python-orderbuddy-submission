def checkout_payload(**overrides) -> dict:
    """Default checkout request payload matching seeded data."""
    data = {
        "originId": "origin_1",
        "menuId": "menu_1",
        "items": [{"menuItemId": "item_available", "quantity": 1}],
        "paymentMethod": "card",
        "customerInfo": {"name": "Alice", "phone": "1234567890"},
    }
    data.update(overrides)
    return data
