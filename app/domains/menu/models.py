from datetime import datetime
from typing import Annotated, Optional
from beanie import Document
from pydantic import BaseModel, BeforeValidator, Field, ConfigDict


def _to_str(v):
    return str(v) if v is not None else v


StrOrObjectId = Annotated[str, BeforeValidator(_to_str)]


class MultilingualText(BaseModel):
    en: str
    es: str = ""
    pt: str = ""


class ModifierOption(BaseModel):
    id: str
    name: Optional[MultilingualText] = None
    label: Optional[MultilingualText] = None
    priceCents: int = 0
    isAvailable: bool = True


class Modifier(BaseModel):
    id: str
    name: Optional[MultilingualText] = None
    maxChoices: int = 0
    freeChoices: int = 0
    extraChoicePriceCents: int = 0
    options: list[ModifierOption] = []
    selectionMode: str = "single"
    type: str = "standard"
    required: bool = False


class Variant(BaseModel):
    id: str
    name: str
    priceCents: int
    default: bool = False


class Category(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    schemaId: Optional[str] = Field(None, alias="_id")
    id: str
    name: Optional[MultilingualText] = None
    sortOrder: int = 0
    description: Optional[MultilingualText] = None
    image: Optional[str] = None


class MenuItemOffer(BaseModel):
    priceCents: int
    currency: str = "USD"


class MenuItemAvailability(BaseModel):
    isAvailable: bool = True
    reason: str = ""


class MenuItem(BaseModel):
    id: str
    name: Optional[MultilingualText] = None
    names: Optional[MultilingualText] = None
    description: Optional[MultilingualText] = None
    descriptions: Optional[MultilingualText] = None
    imageUrls: list[str] = []
    categoryId: Optional[str] = None
    category: Optional[str] = None
    offers: Optional[MenuItemOffer] = None
    availability: Optional[MenuItemAvailability] = None
    priceCents: int
    makingCostCents: int = 0
    isAvailable: bool = True
    stationTags: list[str] = []
    tags: list[str] = []
    modifierIds: list[str] = []
    variants: list[Variant] = []
    modifiers: list[Modifier] = []


class MenuSchedule(BaseModel):
    type: str = "location"
    rules: dict = {}


class Menu(Document):
    restaurantId: str
    locationId: StrOrObjectId
    name: Optional[MultilingualText] = None
    type: str = "standard"
    locales: list[str] = []
    schedule: Optional[MenuSchedule] = None
    salesTax: float = 0.0
    categories: list[Category] = []
    items: list[MenuItem] = []
    menuSlug: Optional[str] = None
    available: bool = True
    modifiers: list[Modifier] = []
    createdAt: Optional[datetime] = None
    updatedAt: Optional[datetime] = None

    class Settings:
        name = "menus"
        indexes = [
            [("restaurantId", 1), ("locationId", 1)],
        ]
