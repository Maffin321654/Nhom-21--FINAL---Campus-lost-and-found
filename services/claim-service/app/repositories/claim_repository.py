from sqlalchemy.orm import Session

from app.models.claim import Claim


class ClaimRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, claim_id: int) -> Claim | None:
        return self.db.get(Claim, claim_id)

    def find_active(self, claimant_id: int, item_id: int) -> Claim | None:
        return (
            self.db.query(Claim)
            .filter(
                Claim.claimant_id == claimant_id,
                Claim.item_id == item_id,
                Claim.status.in_(("PENDING", "APPROVED")),
            )
            .first()
        )

    def find_approved_for_item(self, item_id: int) -> Claim | None:
        return (
            self.db.query(Claim)
            .filter(Claim.item_id == item_id, Claim.status == "APPROVED")
            .first()
        )

    def list_for_claimant(self, claimant_id: int) -> list[Claim]:
        return (
            self.db.query(Claim)
            .filter(Claim.claimant_id == claimant_id)
            .order_by(Claim.created_at.desc(), Claim.id.desc())
            .all()
        )

    def list_for_item(self, item_id: int) -> list[Claim]:
        return (
            self.db.query(Claim)
            .filter(Claim.item_id == item_id)
            .order_by(Claim.created_at.asc(), Claim.id.asc())
            .all()
        )

    def delete_for_item(self, item_id: int) -> int:
        deleted = (
            self.db.query(Claim)
            .filter(Claim.item_id == item_id)
            .delete(synchronize_session=False)
        )
        self.db.commit()
        return deleted
