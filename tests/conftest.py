import asyncio
import hashlib
from copy import deepcopy
from unittest.mock import AsyncMock, patch

import httpx
import pymongo
import pytest
import pytest_asyncio
from bson import ObjectId
from fastapi import FastAPI
from httpx import ASGITransport
from motor.motor_asyncio import AsyncIOMotorClient

TEST_MONGO_URI = "mongodb://localhost:27017"
TEST_DB_NAME = "orderbuddy_test"


def pytest_configure(config):
    def id_for(key: str) -> str:
        return hashlib.sha256(key.encode()).hexdigest()[:24]

    def int_id_for(key: str) -> int:
        return int(hashlib.sha256(key.encode()).hexdigest()[:8], 16)

    pytest.id_for = id_for
    pytest.int_id_for = int_id_for


MENU_ID = ObjectId("aaaaaaaaaaaaaaaaaaaaaaaa")

SHARED_SEED_DATA = {
    "menus": [
        {
            "_id": MENU_ID,
            "restaurantId": "rest_1",
            "locationId": "loc_1",
            "name": {"en": "Test Menu", "es": "Menú", "pt": "Cardápio"},
            "type": "standard",
            "locales": ["en", "es", "pt"],
            "salesTax": 8.25,
            "categories": [],
            "items": [
                {
                    "id": "item_available",
                    "name": {"en": "Burger", "es": "Hamburguesa", "pt": "Hambúrguer"},
                    "names": {"en": "Burger", "es": "Hamburguesa", "pt": "Hambúrguer"},
                    "description": {"en": "Tasty", "es": "Rico", "pt": "Gostoso"},
                    "descriptions": {"en": "Tasty", "es": "Rico", "pt": "Gostoso"},
                    "imageUrls": [],
                    "categoryId": "cat_burgers",
                    "category": "cat_burgers",
                    "offers": {"priceCents": 1000, "currency": "USD"},
                    "availability": {"isAvailable": True, "reason": ""},
                    "priceCents": 1000,
                    "makingCostCents": 0,
                    "isAvailable": True,
                    "stationTags": [],
                    "tags": [],
                    "modifierIds": ["mod_toppings", "mod_sauces", "mod_sides"],
                    "variants": [
                        {"id": "var_large", "name": "Large", "priceCents": 1500, "default": False},
                        {"id": "var_small", "name": "Small", "priceCents": 800, "default": False},
                    ],
                    "modifiers": [
                        {
                            "id": "mod_toppings",
                            "name": {"en": "Toppings", "es": "Toppings", "pt": "Coberturas"},
                            "type": "standard",
                            "selectionMode": "max",
                            "maxChoices": 3,
                            "freeChoices": 1,
                            "extraChoicePriceCents": 200,
                            "required": False,
                            "options": [
                                {
                                    "id": "opt_cheese",
                                    "name": {"en": "Cheese", "es": "Queso", "pt": "Queijo"},
                                    "label": {"en": "Cheese", "es": "Queso", "pt": "Queijo"},
                                    "priceCents": 150,
                                    "isAvailable": True,
                                },
                                {
                                    "id": "opt_bacon",
                                    "name": {"en": "Bacon", "es": "Tocino", "pt": "Bacon"},
                                    "label": {"en": "Bacon", "es": "Tocino", "pt": "Bacon"},
                                    "priceCents": 250,
                                    "isAvailable": True,
                                },
                                {
                                    "id": "opt_lettuce",
                                    "name": {"en": "Lettuce", "es": "Lechuga", "pt": "Alface"},
                                    "label": {"en": "Lettuce", "es": "Lechuga", "pt": "Alface"},
                                    "priceCents": 50,
                                    "isAvailable": True,
                                },
                                {
                                    "id": "opt_tomato",
                                    "name": {"en": "Tomato", "es": "Tomate", "pt": "Tomate"},
                                    "label": {"en": "Tomato", "es": "Tomate", "pt": "Tomate"},
                                    "priceCents": 50,
                                    "isAvailable": True,
                                },
                            ],
                        },
                        {
                            "id": "mod_sauces",
                            "name": {"en": "Sauces", "es": "Salsas", "pt": "Molhos"},
                            "type": "standard",
                            "selectionMode": "max",
                            "maxChoices": 0,
                            "freeChoices": 0,
                            "extraChoicePriceCents": 100,
                            "required": False,
                            "options": [
                                {
                                    "id": "opt_ketchup",
                                    "name": {"en": "Ketchup", "es": "Ketchup", "pt": "Ketchup"},
                                    "label": {"en": "Ketchup", "es": "Ketchup", "pt": "Ketchup"},
                                    "priceCents": 50,
                                    "isAvailable": True,
                                },
                                {
                                    "id": "opt_mustard",
                                    "name": {"en": "Mustard", "es": "Mostaza", "pt": "Mostarda"},
                                    "label": {"en": "Mustard", "es": "Mostaza", "pt": "Mostarda"},
                                    "priceCents": 50,
                                    "isAvailable": True,
                                },
                            ],
                        },
                        {
                            "id": "mod_sides",
                            "name": {"en": "Sides", "es": "Acompañamientos", "pt": "Acompanhamentos"},
                            "type": "standard",
                            "selectionMode": "max",
                            "maxChoices": 3,
                            "freeChoices": 0,
                            "extraChoicePriceCents": 0,
                            "required": False,
                            "options": [
                                {
                                    "id": "opt_fries",
                                    "name": {"en": "Fries", "es": "Papas Fritas", "pt": "Batatas Fritas"},
                                    "label": {"en": "Fries", "es": "Papas Fritas", "pt": "Batatas Fritas"},
                                    "priceCents": 300,
                                    "isAvailable": True,
                                },
                                {
                                    "id": "opt_coleslaw",
                                    "name": {"en": "Coleslaw", "es": "Ensalada", "pt": "Salada"},
                                    "label": {"en": "Coleslaw", "es": "Ensalada", "pt": "Salada"},
                                    "priceCents": 200,
                                    "isAvailable": True,
                                },
                            ],
                        },
                    ],
                },
                {
                    "id": "item_unavailable",
                    "name": {"en": "Seasonal Salad", "es": "Ensalada", "pt": "Salada"},
                    "names": {"en": "Seasonal Salad", "es": "Ensalada", "pt": "Salada"},
                    "description": {"en": "Sold out", "es": "Agotado", "pt": "Esgotado"},
                    "descriptions": {"en": "Sold out", "es": "Agotado", "pt": "Esgotado"},
                    "imageUrls": [],
                    "categoryId": "cat_salads",
                    "category": "cat_salads",
                    "offers": {"priceCents": 750, "currency": "USD"},
                    "availability": {"isAvailable": False, "reason": "unavailable"},
                    "priceCents": 750,
                    "makingCostCents": 0,
                    "isAvailable": False,
                    "stationTags": [],
                    "tags": [],
                    "modifierIds": [],
                    "variants": [],
                    "modifiers": [],
                },
            ],
            "modifiers": [],
            "schedule": {"type": "location", "rules": {}},
        },
    ],
    "campaigns": [
        {
            "restaurantId": "rest_1",
            "locationId": "loc_1",
            "originId": "origin_1",
            "isActive": True,
            "name": "Welcome Discount",
            "type": "flat",
            "reward": {"flatOffCents": 500},
        },
    ],
}


@pytest.fixture(scope="session")
def mongo_client():
    client = pymongo.MongoClient(TEST_MONGO_URI)
    yield client
    client.close()


@pytest.fixture(scope="session")
def test_db(mongo_client):
    return mongo_client[TEST_DB_NAME]


@pytest.fixture(autouse=True)
def seed_data(test_db):
    # Delete all documents instead of dropping collections to avoid index rebuild issues
    for collection_name in SHARED_SEED_DATA:
        test_db[collection_name].delete_many({})
    test_db.orders.delete_many({})

    for collection_name, docs in SHARED_SEED_DATA.items():
        if docs:
            test_db[collection_name].insert_many(deepcopy(docs))
    yield

    for collection_name in SHARED_SEED_DATA:
        test_db[collection_name].delete_many({})
    test_db.orders.delete_many({})


@pytest_asyncio.fixture(loop_scope="function")
async def client(seed_data):
    """Create a test client using create_app() with Beanie initialized for each test."""
    from app.app import create_app
    from app.domains.orders.dependencies import get_payment_service
    from app.domains.orders.payment import PaymentGatewayService
    from app.domains.menu.models import Menu
    from app.domains.campaign.models import Campaign
    from app.domains.orders.models import Order
    from beanie import init_beanie

    loop = asyncio.get_running_loop()
    motor_client = AsyncIOMotorClient(TEST_MONGO_URI, io_loop=loop)
    await init_beanie(
        database=motor_client[TEST_DB_NAME],
        document_models=[Menu, Campaign, Order],
    )

    mock_payment = PaymentGatewayService(base_url="https://fake.api")
    mock_payment.charge = AsyncMock(return_value={"transaction_id": "txn_test"})

    # Use create_app() but patch out the lifespan DB calls since we init Beanie above
    with (
        patch("app.app.connect_db", new=AsyncMock()),
        patch("app.app.disconnect_db", new=AsyncMock()),
    ):
        app = create_app()

    app.dependency_overrides[get_payment_service] = lambda: mock_payment

    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c

    motor_client.close()
