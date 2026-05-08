from typing import Optional
from beanie import Document, PydanticObjectId
from pydantic import BaseModel, ConfigDict


class CampaignReward(BaseModel):
    flatOffCents: int = 0


class Campaign(Document):
    model_config = ConfigDict(extra="allow")  # replaces strict=False

    restaurantId: str
    locationId: str
    originId: str
    isActive: bool = True
    name: Optional[str] = None
    type: Optional[str] = None
    reward: Optional[CampaignReward] = None

    class Settings:
        name = "campaigns"
        indexes = ["restaurantId", "locationId", "originId"]
