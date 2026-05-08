"""Seed the local MongoDB with all collections for benchmarking.

Seeds: restaurants, locations, origins, menus, campaigns, stations, orders_preview
Matches the NestJS schema exactly (camelCase field names).

Usage:
    python -m scripts.seed
"""

import json
from datetime import datetime, timezone

import pymongo

from app.config import get_settings

SEED_DATA = {
    "restaurants": [
        {
            "_id": "rest_1",
            "name": "OrderBuddy Demo Restaurant",
            "concept": "Fast Casual Burgers & Fries",
            "logo": "https://placehold.co/400x400",
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "updatedAt": datetime.now(timezone.utc).isoformat(),
        },
    ],
    "locations": [
        {
            "restaurantId": "rest_1",
            "locationSlug": "demo-downtown",
            "name": "Downtown Location",
            "address": "123 Main St, Austin, TX 78701",
            "timezone": "America/Chicago",
            "isActive": True,
            "qrCodeStyle": {},
            "qrCodeImage": "",
            "qrCodeId": "qr_loc_1",
            "contact": {"email": "demo@orderbuddy.com"},
            "payment": {
                "acceptPayment": False,
                "name": "gravity",
                "oid": "1836843312",
                "emergepayWalletsPublicId": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0aWQiOjE1MDEwLCJvaWQiOjE4MzY4NDMzMTIsInRva2VuX3VzZSI6Im9ydCIsInJuZCI6MTM4NjEyMzM1My40NDM1MTYsImdyb3VwcyI6WyJPcmdBUElVc2VycyJdLCJpYXQiOjE3Njg0MDA0NzN9.QO4a8BVOX4ya2o58w6bH3WPU_C2swNp4Dx-GmnggnHI",
            },
            "workingHours": [
                {"day": "monday", "startTime": "08:00", "endTime": "22:00", "isOpen": True},
                {"day": "tuesday", "startTime": "08:00", "endTime": "22:00", "isOpen": True},
                {"day": "wednesday", "startTime": "08:00", "endTime": "22:00", "isOpen": True},
                {"day": "thursday", "startTime": "08:00", "endTime": "22:00", "isOpen": True},
                {"day": "friday", "startTime": "08:00", "endTime": "23:00", "isOpen": True},
                {"day": "saturday", "startTime": "09:00", "endTime": "23:00", "isOpen": True},
                {"day": "sunday", "startTime": "09:00", "endTime": "21:00", "isOpen": True},
            ],
            "orderTiming": {
                "acceptOrdersAfterMinutes": 0,
                "stopOrdersBeforeMinutes": 15,
            },
            "alertNumbers": [{"phoneNumber": "+15551234567"}],
            "isMobile": False,
            "printers": [],
            "autoAcceptOrder": True,
            "createdAt": datetime.now(timezone.utc),
            "updatedAt": datetime.now(timezone.utc),
        },
    ],
    "origins": [
        {
            "restaurantId": "rest_1",
            "type": "table",
            "label": "Table 1",
            "qrCodeId": "qr_origin_1",
            "qrCode": "https://orderbuddy.com/qr/origin_1",
        },
        {
            "restaurantId": "rest_1",
            "type": "table",
            "label": "Table 2",
            "qrCodeId": "qr_origin_2",
            "qrCode": "https://orderbuddy.com/qr/origin_2",
        },
        {
            "restaurantId": "rest_1",
            "type": "campaign",
            "label": "Summer Promo",
            "qrCodeId": "qr_origin_3",
            "qrCode": "https://orderbuddy.com/qr/origin_3",
        },
    ],
    "stations": [
        {
            "restaurantId": "rest_1",
            "name": "Kitchen",
            "tags": ["kitchen", "grill"],
        },
        {
            "restaurantId": "rest_1",
            "name": "Bar",
            "tags": ["bar", "drinks"],
        },
    ],
    "menus": [
        {
            "restaurantId": "rest_1",
            "menuSlug": "main-menu",
            "name": {"en": "Main Menu", "es": "Menú Principal", "pt": "Cardápio Principal"},
            "type": "standard",
            "locales": ["en", "es", "pt"],
            "salesTax": 8.25,
            "available": True,
            "categories": [
                {
                    "_id": "cat_burgers",
                    "id": "cat_burgers",
                    "name": {"en": "Burgers", "es": "Hamburguesas", "pt": "Hambúrgueres"},
                    "description": {"en": "Hand-crafted burgers", "es": "Hamburguesas artesanales", "pt": "Hambúrgueres artesanais"},
                    "image": "",
                    "sortOrder": 1,
                },
                {
                    "_id": "cat_sides",
                    "id": "cat_sides",
                    "name": {"en": "Sides", "es": "Acompañamientos", "pt": "Acompanhamentos"},
                    "description": {"en": "Perfect sides", "es": "Acompañamientos perfectos", "pt": "Acompanhamentos perfeitos"},
                    "image": "",
                    "sortOrder": 2,
                },
                {
                    "_id": "cat_drinks",
                    "id": "cat_drinks",
                    "name": {"en": "Drinks", "es": "Bebidas", "pt": "Bebidas"},
                    "description": {"en": "Refreshing drinks", "es": "Bebidas refrescantes", "pt": "Bebidas refrescantes"},
                    "image": "",
                    "sortOrder": 3,
                },
            ],
            "items": [
                {
                    "id": "item_classic_burger",
                    "name": {"en": "Classic Burger", "es": "Hamburguesa Clásica", "pt": "Hambúrguer Clássico"},
                    "names": {"en": "Classic Burger", "es": "Hamburguesa Clásica", "pt": "Hambúrguer Clássico"},
                    "description": {"en": "Beef patty, lettuce, tomato, onion", "es": "Carne, lechuga, tomate, cebolla", "pt": "Carne, alface, tomate, cebola"},
                    "descriptions": {"en": "Beef patty, lettuce, tomato, onion", "es": "Carne, lechuga, tomate, cebolla", "pt": "Carne, alface, tomate, cebola"},
                    "imageUrls": ["https://placehold.co/800x600"],
                    "categoryId": "cat_burgers",
                    "category": "cat_burgers",
                    "offers": {"priceCents": 1299, "currency": "USD"},
                    "availability": {"isAvailable": True, "reason": ""},
                    "priceCents": 1299,
                    "makingCostCents": 450,
                    "isAvailable": True,
                    "stationTags": ["kitchen", "grill"],
                    "tags": ["kitchen", "grill"],
                    "variants": [
                        {"id": "var_single", "name": "Single Patty", "priceCents": 1299, "default": True},
                        {"id": "var_double", "name": "Double Patty", "priceCents": 1799, "default": False},
                    ],
                    "modifierIds": ["mod_toppings", "mod_sauces"],
                    "modifiers": [
                        {
                            "id": "mod_toppings",
                            "name": {"en": "Toppings", "es": "Toppings", "pt": "Coberturas"},
                            "type": "standard",
                            "selectionMode": "max",
                            "required": False,
                            "maxChoices": 4,
                            "freeChoices": 2,
                            "extraChoicePriceCents": 150,
                            "options": [
                                {"id": "opt_cheese", "name": {"en": "Cheddar Cheese", "es": "Queso Cheddar", "pt": "Queijo Cheddar"}, "label": {"en": "Cheddar Cheese", "es": "Queso Cheddar", "pt": "Queijo Cheddar"}, "priceCents": 150, "isAvailable": True},
                                {"id": "opt_bacon", "name": {"en": "Bacon", "es": "Tocino", "pt": "Bacon"}, "label": {"en": "Bacon", "es": "Tocino", "pt": "Bacon"}, "priceCents": 250, "isAvailable": True},
                                {"id": "opt_jalapeno", "name": {"en": "Jalapeños", "es": "Jalapeños", "pt": "Jalapeños"}, "label": {"en": "Jalapeños", "es": "Jalapeños", "pt": "Jalapeños"}, "priceCents": 100, "isAvailable": True},
                                {"id": "opt_avocado", "name": {"en": "Avocado", "es": "Aguacate", "pt": "Abacate"}, "label": {"en": "Avocado", "es": "Aguacate", "pt": "Abacate"}, "priceCents": 200, "isAvailable": True},
                                {"id": "opt_egg", "name": {"en": "Fried Egg", "es": "Huevo Frito", "pt": "Ovo Frito"}, "label": {"en": "Fried Egg", "es": "Huevo Frito", "pt": "Ovo Frito"}, "priceCents": 150, "isAvailable": True},
                            ],
                        },
                        {
                            "id": "mod_sauces",
                            "name": {"en": "Sauces", "es": "Salsas", "pt": "Molhos"},
                            "type": "standard",
                            "selectionMode": "max",
                            "required": False,
                            "maxChoices": 2,
                            "freeChoices": 1,
                            "extraChoicePriceCents": 75,
                            "options": [
                                {"id": "opt_ketchup", "name": {"en": "Ketchup", "es": "Ketchup", "pt": "Ketchup"}, "label": {"en": "Ketchup", "es": "Ketchup", "pt": "Ketchup"}, "priceCents": 0, "isAvailable": True},
                                {"id": "opt_mayo", "name": {"en": "Mayo", "es": "Mayonesa", "pt": "Maionese"}, "label": {"en": "Mayo", "es": "Mayonesa", "pt": "Maionese"}, "priceCents": 0, "isAvailable": True},
                                {"id": "opt_bbq", "name": {"en": "BBQ Sauce", "es": "Salsa BBQ", "pt": "Molho BBQ"}, "label": {"en": "BBQ Sauce", "es": "Salsa BBQ", "pt": "Molho BBQ"}, "priceCents": 50, "isAvailable": True},
                                {"id": "opt_ranch", "name": {"en": "Ranch", "es": "Ranch", "pt": "Ranch"}, "label": {"en": "Ranch", "es": "Ranch", "pt": "Ranch"}, "priceCents": 50, "isAvailable": True},
                            ],
                        },
                    ],
                },
                {
                    "id": "item_chicken_burger",
                    "name": {"en": "Chicken Burger", "es": "Hamburguesa de Pollo", "pt": "Hambúrguer de Frango"},
                    "names": {"en": "Chicken Burger", "es": "Hamburguesa de Pollo", "pt": "Hambúrguer de Frango"},
                    "description": {"en": "Grilled chicken breast, lettuce, mayo", "es": "Pechuga a la plancha, lechuga, mayo", "pt": "Peito grelhado, alface, maionese"},
                    "descriptions": {"en": "Grilled chicken breast, lettuce, mayo", "es": "Pechuga a la plancha, lechuga, mayo", "pt": "Peito grelhado, alface, maionese"},
                    "imageUrls": ["https://placehold.co/800x600"],
                    "categoryId": "cat_burgers",
                    "category": "cat_burgers",
                    "offers": {"priceCents": 1199, "currency": "USD"},
                    "availability": {"isAvailable": True, "reason": ""},
                    "priceCents": 1199,
                    "makingCostCents": 400,
                    "isAvailable": True,
                    "stationTags": ["kitchen", "grill"],
                    "tags": ["kitchen", "grill"],
                    "variants": [],
                    "modifierIds": ["mod_chicken_toppings"],
                    "modifiers": [
                        {
                            "id": "mod_chicken_toppings",
                            "name": {"en": "Add-ons", "es": "Extras", "pt": "Adicionais"},
                            "type": "standard",
                            "selectionMode": "max",
                            "required": False,
                            "maxChoices": 3,
                            "freeChoices": 0,
                            "extraChoicePriceCents": 0,
                            "options": [
                                {"id": "opt_swiss", "name": {"en": "Swiss Cheese", "es": "Queso Suizo", "pt": "Queijo Suíço"}, "label": {"en": "Swiss Cheese", "es": "Queso Suizo", "pt": "Queijo Suíço"}, "priceCents": 150, "isAvailable": True},
                                {"id": "opt_mushrooms", "name": {"en": "Mushrooms", "es": "Champiñones", "pt": "Cogumelos"}, "label": {"en": "Mushrooms", "es": "Champiñones", "pt": "Cogumelos"}, "priceCents": 125, "isAvailable": True},
                            ],
                        },
                    ],
                },
                {
                    "id": "item_fries",
                    "name": {"en": "French Fries", "es": "Papas Fritas", "pt": "Batatas Fritas"},
                    "names": {"en": "French Fries", "es": "Papas Fritas", "pt": "Batatas Fritas"},
                    "description": {"en": "Crispy golden fries", "es": "Papas fritas crujientes", "pt": "Batatas fritas crocantes"},
                    "descriptions": {"en": "Crispy golden fries", "es": "Papas fritas crujientes", "pt": "Batatas fritas crocantes"},
                    "imageUrls": [],
                    "categoryId": "cat_sides",
                    "category": "cat_sides",
                    "offers": {"priceCents": 499, "currency": "USD"},
                    "availability": {"isAvailable": True, "reason": ""},
                    "priceCents": 499,
                    "makingCostCents": 100,
                    "isAvailable": True,
                    "stationTags": ["kitchen"],
                    "tags": ["kitchen"],
                    "variants": [
                        {"id": "var_regular_fries", "name": "Regular", "priceCents": 499, "default": True},
                        {"id": "var_large_fries", "name": "Large", "priceCents": 699, "default": False},
                    ],
                    "modifierIds": [],
                    "modifiers": [],
                },
                {
                    "id": "item_onion_rings",
                    "name": {"en": "Onion Rings", "es": "Aros de Cebolla", "pt": "Anéis de Cebola"},
                    "names": {"en": "Onion Rings", "es": "Aros de Cebolla", "pt": "Anéis de Cebola"},
                    "description": {"en": "Beer-battered onion rings", "es": "Aros de cebolla empanizados", "pt": "Anéis de cebola empanados"},
                    "descriptions": {"en": "Beer-battered onion rings", "es": "Aros de cebolla empanizados", "pt": "Anéis de cebola empanados"},
                    "imageUrls": [],
                    "categoryId": "cat_sides",
                    "category": "cat_sides",
                    "offers": {"priceCents": 599, "currency": "USD"},
                    "availability": {"isAvailable": True, "reason": ""},
                    "priceCents": 599,
                    "makingCostCents": 120,
                    "isAvailable": True,
                    "stationTags": ["kitchen"],
                    "tags": ["kitchen"],
                    "variants": [],
                    "modifierIds": [],
                    "modifiers": [],
                },
                {
                    "id": "item_soda",
                    "name": {"en": "Soda", "es": "Refresco", "pt": "Refrigerante"},
                    "names": {"en": "Soda", "es": "Refresco", "pt": "Refrigerante"},
                    "description": {"en": "Fountain drink", "es": "Refresco de fuente", "pt": "Refrigerante"},
                    "descriptions": {"en": "Fountain drink", "es": "Refresco de fuente", "pt": "Refrigerante"},
                    "imageUrls": [],
                    "categoryId": "cat_drinks",
                    "category": "cat_drinks",
                    "offers": {"priceCents": 299, "currency": "USD"},
                    "availability": {"isAvailable": True, "reason": ""},
                    "priceCents": 299,
                    "makingCostCents": 30,
                    "isAvailable": True,
                    "stationTags": ["bar"],
                    "tags": ["bar"],
                    "variants": [
                        {"id": "var_small_soda", "name": "Small", "priceCents": 299, "default": True},
                        {"id": "var_large_soda", "name": "Large", "priceCents": 399, "default": False},
                    ],
                    "modifierIds": [],
                    "modifiers": [],
                },
                {
                    "id": "item_seasonal_salad",
                    "name": {"en": "Seasonal Salad", "es": "Ensalada de Temporada", "pt": "Salada da Estação"},
                    "names": {"en": "Seasonal Salad", "es": "Ensalada de Temporada", "pt": "Salada da Estação"},
                    "description": {"en": "Currently unavailable", "es": "No disponible", "pt": "Indisponível"},
                    "descriptions": {"en": "Currently unavailable", "es": "No disponible", "pt": "Indisponível"},
                    "imageUrls": [],
                    "categoryId": "cat_sides",
                    "category": "cat_sides",
                    "offers": {"priceCents": 899, "currency": "USD"},
                    "availability": {"isAvailable": False, "reason": "unavailable"},
                    "priceCents": 899,
                    "makingCostCents": 200,
                    "isAvailable": False,
                    "stationTags": ["kitchen"],
                    "tags": ["kitchen"],
                    "variants": [],
                    "modifierIds": [],
                    "modifiers": [],
                },
            ],
            "modifiers": [
                {
                    "id": "mod_toppings",
                    "name": {"en": "Toppings", "es": "Toppings", "pt": "Coberturas"},
                    "type": "standard",
                    "selectionMode": "max",
                    "required": False,
                    "maxChoices": 4,
                    "freeChoices": 2,
                    "extraChoicePriceCents": 150,
                    "options": [
                        {"id": "opt_cheese", "label": {"en": "Cheddar Cheese", "es": "Queso Cheddar", "pt": "Queijo Cheddar"}, "priceCents": 150, "isAvailable": True},
                        {"id": "opt_bacon", "label": {"en": "Bacon", "es": "Tocino", "pt": "Bacon"}, "priceCents": 250, "isAvailable": True},
                        {"id": "opt_jalapeno", "label": {"en": "Jalapeños", "es": "Jalapeños", "pt": "Jalapeños"}, "priceCents": 100, "isAvailable": True},
                        {"id": "opt_avocado", "label": {"en": "Avocado", "es": "Aguacate", "pt": "Abacate"}, "priceCents": 200, "isAvailable": True},
                        {"id": "opt_egg", "label": {"en": "Fried Egg", "es": "Huevo Frito", "pt": "Ovo Frito"}, "priceCents": 150, "isAvailable": True},
                    ],
                },
                {
                    "id": "mod_sauces",
                    "name": {"en": "Sauces", "es": "Salsas", "pt": "Molhos"},
                    "type": "standard",
                    "selectionMode": "max",
                    "required": False,
                    "maxChoices": 2,
                    "freeChoices": 1,
                    "extraChoicePriceCents": 75,
                    "options": [
                        {"id": "opt_ketchup", "label": {"en": "Ketchup", "es": "Ketchup", "pt": "Ketchup"}, "priceCents": 0, "isAvailable": True},
                        {"id": "opt_mayo", "label": {"en": "Mayo", "es": "Mayonesa", "pt": "Maionese"}, "priceCents": 0, "isAvailable": True},
                        {"id": "opt_bbq", "label": {"en": "BBQ Sauce", "es": "Salsa BBQ", "pt": "Molho BBQ"}, "priceCents": 50, "isAvailable": True},
                        {"id": "opt_ranch", "label": {"en": "Ranch", "es": "Ranch", "pt": "Ranch"}, "priceCents": 50, "isAvailable": True},
                    ],
                },
                {
                    "id": "mod_chicken_toppings",
                    "name": {"en": "Add-ons", "es": "Extras", "pt": "Adicionais"},
                    "type": "standard",
                    "selectionMode": "max",
                    "required": False,
                    "maxChoices": 3,
                    "freeChoices": 0,
                    "extraChoicePriceCents": 0,
                    "options": [
                        {"id": "opt_swiss", "label": {"en": "Swiss Cheese", "es": "Queso Suizo", "pt": "Queijo Suíço"}, "priceCents": 150, "isAvailable": True},
                        {"id": "opt_mushrooms", "label": {"en": "Mushrooms", "es": "Champiñones", "pt": "Cogumelos"}, "priceCents": 125, "isAvailable": True},
                    ],
                },
            ],
            "schedule": {"type": "location", "rules": {}},
            "createdAt": datetime.now(timezone.utc),
            "updatedAt": datetime.now(timezone.utc),
        },
    ],
    "campaigns": [
        {
            "restaurantId": "rest_1",
            "name": "Welcome Discount",
            "type": "flat",
            "reward": {"flatOffCents": 500},
            "isActive": True,
            "createdAt": datetime.now(timezone.utc),
            "updatedAt": datetime.now(timezone.utc),
        },
    ],
}


def checkout_payload(**overrides) -> dict:
    """Default checkout request payload matching seeded data."""
    data = {
        "originId": "origin_1",
        "menuId": "menu_1",
        "items": [{"menuItemId": "item_classic_burger", "quantity": 1}],
        "paymentMethod": "card",
        "customerInfo": {"name": "Alice", "phone": "1234567890"},
    }
    data.update(overrides)
    return data


def seed(db_name: str = None, mongo_uri: str = None):
    settings = get_settings()
    db_name = db_name or settings.MONGO_DB_NAME
    mongo_uri = mongo_uri or settings.MONGO_URI

    client = pymongo.MongoClient(mongo_uri)
    db = client[db_name]

    # Drop all seeded collections
    collections = ["restaurants", "locations", "origins", "stations", "menus", "campaigns", "orders", "orders_preview"]
    for name in collections:
        db[name].drop()

    # Insert seed data — some collections need locationId back-patched
    # 1. Restaurants
    db.restaurants.insert_many(SEED_DATA["restaurants"])
    print(f"  restaurants: {len(SEED_DATA['restaurants'])}")

    # 2. Locations — insert and capture _id
    location_docs = SEED_DATA["locations"]
    result = db.locations.insert_many(location_docs)
    loc_id = result.inserted_ids[0]
    print(f"  locations:   {len(location_docs)} (locationId={loc_id})")

    # 3. Origins — patch locationId
    origin_docs = SEED_DATA["origins"]
    for doc in origin_docs:
        doc["locationId"] = loc_id
    result = db.origins.insert_many(origin_docs)
    origin_ids = result.inserted_ids
    print(f"  origins:     {len(origin_docs)}")

    # 4. Stations — patch locationId
    station_docs = SEED_DATA["stations"]
    for doc in station_docs:
        doc["locationId"] = loc_id
    db.stations.insert_many(station_docs)
    print(f"  stations:    {len(station_docs)}")

    # 5. Menus — patch locationId
    menu_docs = SEED_DATA["menus"]
    for doc in menu_docs:
        doc["locationId"] = loc_id
    result = db.menus.insert_many(menu_docs)
    menu_id = result.inserted_ids[0]
    print(f"  menus:       {len(menu_docs)} (menuId={menu_id})")

    # 6. Campaigns — patch locationId and originId
    campaign_docs = SEED_DATA["campaigns"]
    for doc in campaign_docs:
        doc["locationId"] = loc_id
        doc["originId"] = origin_ids[0]  # Table 1
    db.campaigns.insert_many(campaign_docs)
    print(f"  campaigns:   {len(campaign_docs)}")

    client.close()

    return {
        "locationId": str(loc_id),
        "originIds": [str(oid) for oid in origin_ids],
        "menuId": str(menu_id),
    }


def main():
    settings = get_settings()
    print(f"Seeding database '{settings.MONGO_DB_NAME}' at {settings.MONGO_URI}...")
    print()

    ids = seed()

    print()
    print(f"Done! locationId={ids['locationId']}, menuId={ids['menuId']}")
    print(f"originIds={ids['originIds']}")
    print()

    # Print sample curl
    payload = checkout_payload(originId=ids["originIds"][0], menuId=ids["menuId"])
    print("Sample checkout curl:")
    print()
    print(f"curl -X POST http://localhost:8000/api/v1/orders/checkout \\")
    print(f"  -H 'Content-Type: application/json' \\")
    print(f"  -d '{json.dumps(payload)}'")
    print()
    print("Payload:")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
