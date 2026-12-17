from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import require_admin
from app.models.organization import Organization
from app.models.user import User
from app.schemas.common import Response
from app.schemas.organization import OrganizationOut, OrganizationUpdate
from app.services.etims_service import test_connection
from app.services.pdf_service import DOCUMENT_TEMPLATES
from app.utils.plan_limits import PLANS, template_min_plan

router = APIRouter(prefix="/api/organization", tags=["organization"])


@router.get("", response_model=Response[OrganizationOut])
async def get_organization(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    result = await db.execute(
        select(Organization).where(Organization.id == current_user.organization_id)
    )
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return Response(data=OrganizationOut.from_orm_with_flags(org))


@router.put("", response_model=Response[OrganizationOut])
async def update_organization(
    payload: OrganizationUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    result = await db.execute(
        select(Organization).where(Organization.id == current_user.organization_id)
    )
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    changes = payload.model_dump(exclude_unset=True)
    chosen = changes.get("document_template")
    # Re-saving the template already in use is always fine (the settings form sends it every time, and
    # a business keeps a template its plan used to include). Only a new choice is checked against the plan.
    if chosen is not None and chosen != org.document_template:
        if chosen not in DOCUMENT_TEMPLATES:
            raise HTTPException(status_code=422, detail="Unknown document template")
        if chosen not in PLANS.get(org.plan, PLANS["free"])["templates"]:
            need = (template_min_plan(chosen) or "business").capitalize()
            raise HTTPException(
                status_code=403,
                detail=f"The {chosen.capitalize()} template is available on the {need} plan and above.",
            )

    for field, value in changes.items():
        setattr(org, field, value)

    await db.flush()
    await db.refresh(org)
    return Response(data=OrganizationOut.from_orm_with_flags(org))


@router.post("/etims-test")
async def etims_test_connection(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Test KRA eTIMS credentials without submitting an invoice."""
    result = await db.execute(select(Organization).where(Organization.id == current_user.organization_id))
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return await test_connection(org)
