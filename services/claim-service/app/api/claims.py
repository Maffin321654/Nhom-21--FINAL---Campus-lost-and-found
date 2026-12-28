import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Path
from sqlalchemy.orm import Session

from app.api.deps import get_bearer_header, get_current_user
from app.core.config import settings
from app.db.session import get_db
from app.schemas.claim import ClaimCreate, ClaimResponse, CurrentUser
from app.services.claim_service import ClaimService

router = APIRouter(prefix="/claims", tags=["claims"])

ClaimId = Annotated[int, Path(title="The ID of the claim", ge=1)]
ItemId = Annotated[int, Path(title="The ID of the item", ge=1)]


def _service(
    db: Annotated[Session, Depends(get_db)],
    authorization: Annotated[str, Depends(get_bearer_header)],
) -> ClaimService:
    return ClaimService(db, authorization=authorization)


@router.post("", response_model=ClaimResponse, status_code=201)
async def create_claim(
    claim: ClaimCreate,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[ClaimService, Depends(_service)],
):
    return service.create(claim, user)


@router.get("/my", response_model=list[ClaimResponse])
async def read_my_claims(
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[ClaimService, Depends(_service)],
):
    return service.list_mine(user)


@router.get("/item/{item_id}", response_model=list[ClaimResponse])
async def read_item_claims(
    item_id: ItemId,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[ClaimService, Depends(_service)],
):
    return service.list_for_item(item_id, user)


@router.delete("/item/{item_id}", status_code=204)
async def delete_item_claims(
    item_id: ItemId,
    x_service_key: Annotated[str | None, Header()] = None,
    db: Annotated[Session, Depends(get_db)] = None,
):
    if not x_service_key or not secrets.compare_digest(
        x_service_key, settings.SERVICE_API_KEY
    ):
        raise HTTPException(status_code=401, detail="Invalid service key")
    ClaimService(db).delete_for_item(item_id)


@router.get("/{claim_id}", response_model=ClaimResponse)
async def read_claim(
    claim_id: ClaimId,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[ClaimService, Depends(_service)],
):
    return service.get_one(claim_id, user)


@router.put("/{claim_id}/approve", response_model=ClaimResponse)
async def approve_claim(
    claim_id: ClaimId,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[ClaimService, Depends(_service)],
):
    return service.approve(claim_id, user)


@router.put("/{claim_id}/reject", response_model=ClaimResponse)
async def reject_claim(
    claim_id: ClaimId,
    user: Annotated[CurrentUser, Depends(get_current_user)],
    service: Annotated[ClaimService, Depends(_service)],
):
    return service.reject(claim_id, user)
