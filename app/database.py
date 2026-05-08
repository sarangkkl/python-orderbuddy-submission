from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie

from app.config import Settings

_motor_client: AsyncIOMotorClient | None = None


async def connect_db(settings: Settings) -> None:
    global _motor_client
    from app.domains.menu.models import Menu
    from app.domains.campaign.models import Campaign
    from app.domains.orders.models import Order

    _motor_client = AsyncIOMotorClient(settings.MONGO_URI)
    await init_beanie(
        database=_motor_client[settings.MONGO_DB_NAME],
        document_models=[Menu, Campaign, Order],
    )


async def disconnect_db() -> None:
    if _motor_client:
        _motor_client.close()
