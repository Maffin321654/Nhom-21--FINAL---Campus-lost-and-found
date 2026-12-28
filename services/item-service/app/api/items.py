from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Path, Query, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.api.deps import bearer_scheme, get_current_user, get_optional_user
from app.clients.user_client import UserServiceClient
from app.core.config import settings
from app.db.session import get_db
from app.schemas.item import CurrentUser, ItemCreate, ItemResponse, ItemUpdate
from app.services.item_service import ItemService

router = APIRouter(prefix="/items", tags=["items"])
user_client = UserServiceClient(settings.USER_SERVICE_URL)

ItemId = Annotated[int, Path(title="The ID of the item", ge=1)]


@router.post("", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
async def create_item(
    item: ItemCreate,
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)],
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    user_client.get_user(user.id, f"Bearer {credentials.credentials}")
    return ItemService(db).create(item, user)


@router.get("", response_model=list[ItemResponse])
async def read_items(
    item_type: Annotated[Literal["LOST", "FOUND"] | None, Query(alias="type")] = None,
    category: Annotated[str | None, Query(max_length=50)] = None,
    status_filter: Annotated[
        Literal["OPEN", "RESOLVED"] | None, Query(alias="status")
    ] = None,
    location: Annotated[str | None, Query(max_length=120)] = None,
    keyword: Annotated[str | None, Query(max_length=120)] = None,
    mine: Annotated[bool, Query()] = False,
    user: Annotated[CurrentUser | None, Depends(get_optional_user)] = None,
    db: Annotated[Session, Depends(get_db)] = None,
):
    return ItemService(db).list_items(
        item_type=item_type,
        category=category,
        status=status_filter,
        location=location,
        keyword=keyword,
        mine=mine,
        user=user,
    )


@router.get("/{item_id}", response_model=ItemResponse)
async def read_item(
    item_id: ItemId,
    db: Annotated[Session, Depends(get_db)],
):
    return ItemService(db).get(item_id)


@router.put("/{item_id}", response_model=ItemResponse)
async def update_item(
    item_id: ItemId,
    item: ItemUpdate,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    return ItemService(db).update(item_id, item, user)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(
    item_id: ItemId,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    ItemService(db).delete(item_id, user)


@router.put("/{item_id}/resolve", response_model=ItemResponse)
async def resolve_item(
    item_id: ItemId,
    x_service_key: Annotated[str | None, Header()] = None,
    db: Annotated[Session, Depends(get_db)] = None,
):
    return ItemService(db).resolve(item_id, x_service_key)
