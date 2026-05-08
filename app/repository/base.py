from typing import Any, Generic, Type, TypeVar
from beanie import Document
from app.core.exceptions import NotFoundException

T = TypeVar("T", bound=Document)


class BaseRepository(Generic[T]):
    def __init__(self, model: Type[T]) -> None:
        self.model = model

    async def find_one(self, **filters: Any) -> T | None:
        return await self.model.find_one(filters)

    async def get_by_id(self, doc_id: str) -> T:
        from beanie import PydanticObjectId
        doc = await self.model.get(PydanticObjectId(doc_id))
        if not doc:
            raise NotFoundException(self.model.__name__, doc_id)
        return doc

    async def create(self, **data: Any) -> T:
        doc = self.model(**data)
        await doc.insert()
        return doc

    async def update_by_id(self, doc_id: str, **data: Any) -> T:
        doc = await self.get_by_id(doc_id)
        for key, value in data.items():
            setattr(doc, key, value)
        await doc.save()
        return doc

    # Unused methods — keep with pragma: no cover
    async def find(self, skip=0, limit=0, order_by=None, **filters):  # pragma: no cover
        qs = self.model.find(filters)
        if order_by:
            qs = qs.sort(order_by)
        if skip:
            qs = qs.skip(skip)
        if limit:
            qs = qs.limit(limit)
        return await qs.to_list()

    async def exists(self, **filters) -> bool:  # pragma: no cover
        return await self.model.find(filters).count() > 0

    async def count(self, **filters) -> int:  # pragma: no cover
        return await self.model.find(filters).count()

    async def delete_by_id(self, doc_id: str) -> bool:  # pragma: no cover
        doc = await self.get_by_id(doc_id)
        await doc.delete()
        return True

    async def delete_many(self, **filters) -> int:  # pragma: no cover
        result = await self.model.find(filters).delete()
        return result.deleted_count

    async def create_many(self, items: list[dict]) -> list[T]:  # pragma: no cover
        docs = [self.model(**item) for item in items]
        await self.model.insert_many(docs)
        return docs

    async def distinct(self, field: str, **filters) -> list:  # pragma: no cover
        return await self.model.find(filters).distinct(field)

    async def aggregate(self, pipeline: list[dict]) -> list[dict]:  # pragma: no cover
        return await self.model.aggregate(pipeline).to_list()
