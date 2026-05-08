from app.domains.campaign.models import Campaign
from app.repository.base import BaseRepository


class CampaignRepository(BaseRepository[Campaign]):
    def __init__(self) -> None:
        super().__init__(Campaign)

    async def find_active_campaign(
        self, restaurantId: str, locationId: str, originId: str
    ) -> Campaign | None:
        return await self.find_one(
            restaurantId=restaurantId,
            locationId=locationId,
            originId=originId,
            isActive=True,
        )
