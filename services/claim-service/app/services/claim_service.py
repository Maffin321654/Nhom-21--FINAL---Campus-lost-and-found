import logging
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.clients.item_client import ItemServiceClient
from app.clients.user_client import UserServiceClient
from app.core.config import settings
from app.models.claim import Claim
from app.repositories.claim_repository import ClaimRepository
from app.schemas.claim import ClaimCreate, CurrentUser

logger = logging.getLogger("claim-service")


class ClaimService:
    def __init__(self, db: Session, authorization: str | None = None):
        self.db = db
        self.repo = ClaimRepository(db)
        self.items = ItemServiceClient(settings.ITEM_SERVICE_URL, settings.SERVICE_API_KEY)
        self.users = UserServiceClient(settings.USER_SERVICE_URL)
        self.authorization = authorization or ""

    def create(self, data: ClaimCreate, user: CurrentUser) -> Claim:
        self.users.get_user(user.id, self.authorization)
        item = self.items.get_item(data.item_id)
        if item.get("status") != "OPEN":
            raise HTTPException(
                status_code=409, detail="Only OPEN items can be claimed"
            )
        if self.repo.find_active(user.id, data.item_id):
            raise HTTPException(
                status_code=409,
                detail="You already have a pending or approved claim for this item",
            )
        now = datetime.utcnow()
        claim = Claim(
            item_id=data.item_id,
            claimant_id=user.id,
            message=data.message.strip(),
            status="PENDING",
            created_at=now,
            updated_at=now,
        )
        self.db.add(claim)
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=409,
                detail="You already have a pending or approved claim for this item",
            )
        self.db.refresh(claim)
        logger.info(
            "Created claim id=%s item_id=%s claimant_id=%s",
            claim.id,
            claim.item_id,
            claim.claimant_id,
        )
        return claim

    def get_one(self, claim_id: int, user: CurrentUser) -> Claim:
        claim = self._get_or_404(claim_id)
        if user.role == "ADMIN" or claim.claimant_id == user.id:
            return claim
        item = self.items.get_item(claim.item_id)
        if item.get("reporter_id") == user.id:
            return claim
        raise HTTPException(status_code=403, detail="You cannot view this claim")

    def list_mine(self, user: CurrentUser) -> list[Claim]:
        return self.repo.list_for_claimant(user.id)

    def list_for_item(self, item_id: int, user: CurrentUser) -> list[Claim]:
        item = self.items.get_item(item_id)
        self._assert_can_moderate(item, user)
        return self.repo.list_for_item(item_id)

    def approve(self, claim_id: int, user: CurrentUser) -> Claim:
        claim = self._get_or_404(claim_id)
        if claim.status == "REJECTED":
            raise HTTPException(
                status_code=409, detail="Cannot approve a rejected claim"
            )
        if claim.status == "APPROVED":
            raise HTTPException(status_code=409, detail="Claim is already approved")

        item = self.items.get_item(claim.item_id)
        self._assert_can_moderate(item, user)
        if item.get("status") != "OPEN":
            raise HTTPException(
                status_code=409,
                detail="Only an OPEN item can have a claim approved",
            )
        existing = self.repo.find_approved_for_item(claim.item_id)
        if existing is not None and existing.id != claim.id:
            raise HTTPException(
                status_code=409, detail="This item already has an approved claim"
            )

        # Keep the APPROVED write in this transaction until Item Service succeeds.
        # If the REST call fails, rollback so the claim stays PENDING.
        claim.status = "APPROVED"
        claim.updated_at = datetime.utcnow()
        item_id = claim.item_id
        logger.info(
            "Approving claim id=%s for item id=%s by user id=%s",
            claim.id,
            item_id,
            user.id,
        )
        try:
            self.items.resolve_item(item_id)
        except HTTPException:
            self.db.rollback()
            logger.error(
                "Rolled back claim id=%s because Item Service did not resolve item id=%s",
                claim_id,
                item_id,
            )
            raise
        self.db.commit()
        self.db.refresh(claim)
        logger.info(
            "Claim id=%s APPROVED and item id=%s set to RESOLVED",
            claim.id,
            claim.item_id,
        )
        return claim

    def reject(self, claim_id: int, user: CurrentUser) -> Claim:
        claim = self._get_or_404(claim_id)
        if claim.status == "APPROVED":
            raise HTTPException(
                status_code=409, detail="Cannot reject an approved claim"
            )
        if claim.status == "REJECTED":
            raise HTTPException(status_code=409, detail="Claim is already rejected")
        item = self.items.get_item(claim.item_id)
        self._assert_can_moderate(item, user)
        claim.status = "REJECTED"
        claim.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(claim)
        logger.info(
            "Rejected claim id=%s; item id=%s status left unchanged",
            claim.id,
            claim.item_id,
        )
        return claim

    def delete_for_item(self, item_id: int) -> int:
        deleted = self.repo.delete_for_item(item_id)
        logger.info("Deleted %s claims for item id=%s", deleted, item_id)
        return deleted

    def _get_or_404(self, claim_id: int) -> Claim:
        claim = self.repo.get_by_id(claim_id)
        if claim is None:
            raise HTTPException(status_code=404, detail="Claim not found")
        return claim

    def _assert_can_moderate(self, item: dict, user: CurrentUser) -> None:
        if user.role == "ADMIN" or item.get("reporter_id") == user.id:
            return
        raise HTTPException(
            status_code=403,
            detail="Only the item owner or an admin can manage claims for this item",
        )
