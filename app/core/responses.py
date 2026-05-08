from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    ok: bool = True
    data: T


class ApiListResponse(BaseModel, Generic[T]):
    ok: bool = True
    data: list[T]
