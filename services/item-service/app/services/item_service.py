import logging
import secrets
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import or_, update
from sqlalchemy.orm import Session

from app.clients.claim_client import ClaimServiceClient
from app.core.config import settings
from app.models.item import Item
from app.repositories.item_repository import ItemRepository
from app.schemas.item import CurrentUser, ItemCreate, ItemUpdate

logger = logging.getLogger("item-service")


class ItemService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ItemRepository(db)
        self.claims = ClaimServiceClient(settings.CLAIM_SERVICE_URL, settings.SERVICE_API_KEY)

    def create(self, data: ItemCreate, user: CurrentUser) -> Item:
        now = datetime.utcnow()
        item = Item(
            title=data.title.strip(),
            description=data.description.strip(),
            category=data.category,
            type=data.type,
            location=data.location.strip(),
            event_date=data.event_date,
            status="OPEN",
            reporter_id=user.id,
            created_at=now,
            updated_at=now,
        )
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        logger.info(
            "Created item id=%s type=%s reporter_id=%s",
            item.id,
            item.type,
            item.reporter_id,
        )
        return item

    def get(self, item_id: int) -> Item:
        item = self.repo.get_by_id(item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Item not found")
        return item

    def list_items(
        self,
        *,
        item_type: str | None,
        category: str | None,
        status: str | None,
        location: str | None,
        keyword: str | None,
        mine: bool,
        user: CurrentUser | None,
    ) -> list[Item]:
        query = self.db.query(Item)
        if item_type:
            query = query.filter(Item.type == item_type)
        if category:
            query = query.filter(Item.category == category)
        if status:
            query = query.filter(Item.status == status)
        if location and location.strip():
            query = query.filter(Item.location.ilike(f"%{location.strip()}%"))
        if keyword and keyword.strip():
            like = f"%{keyword.strip()}%"
            query = query.filter(
                or_(Item.title.ilike(like), Item.description.ilike(like))
            )
        if mine:
            if user is None:
                raise HTTPException(status_code=401, detail="Not authenticated")
            query = query.filter(Item.reporter_id == user.id)
        return query.order_by(Item.created_at.desc(), Item.id.desc()).all()

    def update(self, item_id: int, data: ItemUpdate, user: CurrentUser) -> Item:
        item = self.get(item_id)
        self._assert_can_modify(item, user)
        changes = data.model_dump(exclude_unset=True)
        if not changes:
            raise HTTPException(status_code=400, detail="No fields to update")
        for key, value in changes.items():
            if isinstance(value, str):
                value = value.strip()
            setattr(item, key, value)
        item.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(item)
        logger.info("Updated item id=%s by user id=%s", item.id, user.id)
        return item

    def delete(self, item_id: int, user: CurrentUser) -> None:
        item = self.get(item_id)
        self._assert_can_modify(item, user)
        # Drop claims first. If Claim Service fails, the item stays.
        self.claims.delete_for_item(item_id)
        self.db.delete(item)
        self.db.commit()
        logger.info("Deleted item id=%s by user id=%s", item_id, user.id)

    def resolve(self, item_id: int, service_key: str | None) -> Item:
        """Called by Claim Service only. Users cannot set RESOLVED themselves."""
        if not service_key or not secrets.compare_digest(
            service_key, settings.SERVICE_API_KEY
        ):
            raise HTTPException(status_code=401, detail="Invalid service key")
        item = self.get(item_id)
        now = datetime.utcnow()
        # One writer wins. A second resolve of the same OPEN row updates nothing.
        result = self.db.execute(
            update(Item)
            .where(Item.id == item_id, Item.status == "OPEN")
            .values(status="RESOLVED", updated_at=now, version=Item.version + 1)
        )
        self.db.commit()
        if result.rowcount != 1:
            self.db.rollback()
            logger.info(
                "Resolve race lost for item id=%s; status stays unchanged",
                item_id,
            )
            raise HTTPException(
                status_code=409,
                detail="Item is already resolved",
            )
        self.db.refresh(item)
        logger.info(
            "Item id=%s marked RESOLVED by Claim Service version=%s",
            item.id,
            item.version,
        )
        return item

    def _assert_can_modify(self, item: Item, user: CurrentUser) -> None:
        if user.role == "ADMIN" or item.reporter_id == user.id:
            return
        raise HTTPException(
            status_code=403, detail="You can only modify your own items"
        )
