from app.domains.menu.models import Menu
from app.repository.base import BaseRepository


class MenuRepository(BaseRepository[Menu]):
    def __init__(self) -> None:
        super().__init__(Menu)

    async def find_by_menu_id(self, menu_id: str) -> Menu | None:
        from beanie import PydanticObjectId
        return await self.model.get(PydanticObjectId(menu_id))
