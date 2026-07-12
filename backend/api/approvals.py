import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.organization import Organization


router = APIRouter(
    prefix="/approvals",
    tags=["Approvals"],
)


TABLE_NAME = "approval_center_items"


class CreateApprovalRequest(BaseModel):
    title: str
    description: str | None = None
    request_type: str = "dashboard"
    object_type: str = "dashboard"
    object_id: str | None = None
    requested_by: str | None = "System"
    risk_level: str = "medium"


class ApprovalDecisionRequest(BaseModel):
    approver_notes: str | None = None


def get_or_create_demo_organization(db: Session) -> Organization:
    organization = (
        db.query(Organization)
        .filter(Organization.name == "Demo Company")
        .first()
    )

    if organization:
        return organization

    organization = Organization(
        name="Demo Company",
        status="active",
    )

    db.add(organization)
    db.commit()
    db.refresh(organization)

    return organization


def ensure_approvals_table(db: Session) -> None:
    db.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                id TEXT PRIMARY KEY,
                organization_id TEXT,
                title TEXT NOT NULL,
                description TEXT,
                request_type TEXT,
                object_type TEXT,
                object_id TEXT,
                requested_by TEXT,
                status TEXT,
                risk_level TEXT,
                approver_notes TEXT,
                created_at TEXT,
                updated_at TEXT,
                approved_at TEXT,
                rejected_at TEXT
            )
            """
        )
    )

    db.commit()


def row_to_dict(row: Any) -> dict[str, Any]:
    return dict(row)


@router.get("")
def list_approvals(db: Session = Depends(get_db)) -> dict[str, Any]:
    ensure_approvals_table(db)

    rows = db.execute(
        text(
            f"""
            SELECT
                id,
                organization_id,
                title,
                description,
                request_type,
                object_type,
                object_id,
                requested_by,
                status,
                risk_level,
                approver_notes,
                created_at,
                updated_at,
                approved_at,
                rejected_at
            FROM {TABLE_NAME}
            ORDER BY created_at DESC
            """
        )
    ).mappings().all()

    return {
        "total": len(rows),
        "approvals": [row_to_dict(row) for row in rows],
    }


@router.post("")
def create_approval(
    request: CreateApprovalRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_approvals_table(db)

    organization = get_or_create_demo_organization(db)

    title = request.title.strip()

    if not title:
        raise HTTPException(
            status_code=400,
            detail="Approval title is required.",
        )

    approval_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    db.execute(
        text(
            f"""
            INSERT INTO {TABLE_NAME} (
                id,
                organization_id,
                title,
                description,
                request_type,
                object_type,
                object_id,
                requested_by,
                status,
                risk_level,
                approver_notes,
                created_at,
                updated_at,
                approved_at,
                rejected_at
            )
            VALUES (
                :id,
                :organization_id,
                :title,
                :description,
                :request_type,
                :object_type,
                :object_id,
                :requested_by,
                :status,
                :risk_level,
                :approver_notes,
                :created_at,
                :updated_at,
                :approved_at,
                :rejected_at
            )
            """
        ),
        {
            "id": approval_id,
            "organization_id": organization.id,
            "title": title,
            "description": request.description,
            "request_type": request.request_type,
            "object_type": request.object_type,
            "object_id": request.object_id,
            "requested_by": request.requested_by or "System",
            "status": "pending",
            "risk_level": request.risk_level,
            "approver_notes": None,
            "created_at": now,
            "updated_at": now,
            "approved_at": None,
            "rejected_at": None,
        },
    )

    db.commit()

    return {
        "message": "Approval request created successfully.",
        "approval": {
            "id": approval_id,
            "title": title,
            "status": "pending",
            "risk_level": request.risk_level,
        },
    }


@router.post("/sample")
def create_sample_approval(db: Session = Depends(get_db)) -> dict[str, Any]:
    ensure_approvals_table(db)

    organization = get_or_create_demo_organization(db)

    approval_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    db.execute(
        text(
            f"""
            INSERT INTO {TABLE_NAME} (
                id,
                organization_id,
                title,
                description,
                request_type,
                object_type,
                object_id,
                requested_by,
                status,
                risk_level,
                approver_notes,
                created_at,
                updated_at,
                approved_at,
                rejected_at
            )
            VALUES (
                :id,
                :organization_id,
                :title,
                :description,
                :request_type,
                :object_type,
                :object_id,
                :requested_by,
                :status,
                :risk_level,
                :approver_notes,
                :created_at,
                :updated_at,
                :approved_at,
                :rejected_at
            )
            """
        ),
        {
            "id": approval_id,
            "organization_id": organization.id,
            "title": "Approve Election Analysis Dashboard",
            "description": (
                "Review and approve the generated Election Analysis Dashboard "
                "before sharing it with business users."
            ),
            "request_type": "dashboard_publish",
            "object_type": "dashboard",
            "object_id": None,
            "requested_by": "Analytics System",
            "status": "pending",
            "risk_level": "medium",
            "approver_notes": None,
            "created_at": now,
            "updated_at": now,
            "approved_at": None,
            "rejected_at": None,
        },
    )

    db.commit()

    return {
        "message": "Sample approval request created successfully.",
        "approval": {
            "id": approval_id,
            "title": "Approve Election Analysis Dashboard",
            "status": "pending",
        },
    }


@router.post("/{approval_id}/approve")
def approve_request(
    approval_id: str,
    request: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_approvals_table(db)

    now = datetime.utcnow().isoformat()

    result = db.execute(
        text(
            f"""
            UPDATE {TABLE_NAME}
            SET
                status = 'approved',
                approver_notes = :approver_notes,
                updated_at = :updated_at,
                approved_at = :approved_at,
                rejected_at = NULL
            WHERE id = :approval_id
            """
        ),
        {
            "approval_id": approval_id,
            "approver_notes": request.approver_notes,
            "updated_at": now,
            "approved_at": now,
        },
    )

    db.commit()

    if result.rowcount == 0:
        raise HTTPException(
            status_code=404,
            detail="Approval request not found.",
        )

    return {
        "message": "Approval request approved successfully.",
    }


@router.post("/{approval_id}/reject")
def reject_request(
    approval_id: str,
    request: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_approvals_table(db)

    now = datetime.utcnow().isoformat()

    result = db.execute(
        text(
            f"""
            UPDATE {TABLE_NAME}
            SET
                status = 'rejected',
                approver_notes = :approver_notes,
                updated_at = :updated_at,
                approved_at = NULL,
                rejected_at = :rejected_at
            WHERE id = :approval_id
            """
        ),
        {
            "approval_id": approval_id,
            "approver_notes": request.approver_notes,
            "updated_at": now,
            "rejected_at": now,
        },
    )

    db.commit()

    if result.rowcount == 0:
        raise HTTPException(
            status_code=404,
            detail="Approval request not found.",
        )

    return {
        "message": "Approval request rejected successfully.",
    }


@router.delete("/{approval_id}")
def delete_approval(
    approval_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_approvals_table(db)

    result = db.execute(
        text(
            f"""
            DELETE FROM {TABLE_NAME}
            WHERE id = :approval_id
            """
        ),
        {
            "approval_id": approval_id,
        },
    )

    db.commit()

    if result.rowcount == 0:
        raise HTTPException(
            status_code=404,
            detail="Approval request not found.",
        )

    return {
        "message": "Approval request deleted successfully.",
    }