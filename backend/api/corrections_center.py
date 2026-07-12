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
    prefix="/corrections-center",
    tags=["Corrections Center"],
)


TABLE_NAME = "correction_center_items"


class CreateCorrectionRequest(BaseModel):
    question: str
    wrong_sql: str | None = None
    corrected_sql: str | None = None
    correction_type: str = "sql"
    explanation: str | None = None
    status: str = "active"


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


def ensure_corrections_table(db: Session) -> None:
    db.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                id TEXT PRIMARY KEY,
                organization_id TEXT,
                question TEXT NOT NULL,
                wrong_sql TEXT,
                corrected_sql TEXT,
                correction_type TEXT,
                explanation TEXT,
                status TEXT,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
    )

    db.commit()


@router.get("")
def list_corrections(db: Session = Depends(get_db)) -> dict[str, Any]:
    ensure_corrections_table(db)

    rows = db.execute(
        text(
            f"""
            SELECT
                id,
                organization_id,
                question,
                wrong_sql,
                corrected_sql,
                correction_type,
                explanation,
                status,
                created_at,
                updated_at
            FROM {TABLE_NAME}
            ORDER BY created_at DESC
            """
        )
    ).mappings().all()

    return {
        "total": len(rows),
        "corrections": [dict(row) for row in rows],
    }


@router.post("")
def create_correction(
    request: CreateCorrectionRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_corrections_table(db)

    organization = get_or_create_demo_organization(db)

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question is required.",
        )

    correction_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    db.execute(
        text(
            f"""
            INSERT INTO {TABLE_NAME} (
                id,
                organization_id,
                question,
                wrong_sql,
                corrected_sql,
                correction_type,
                explanation,
                status,
                created_at,
                updated_at
            )
            VALUES (
                :id,
                :organization_id,
                :question,
                :wrong_sql,
                :corrected_sql,
                :correction_type,
                :explanation,
                :status,
                :created_at,
                :updated_at
            )
            """
        ),
        {
            "id": correction_id,
            "organization_id": organization.id,
            "question": question,
            "wrong_sql": request.wrong_sql,
            "corrected_sql": request.corrected_sql,
            "correction_type": request.correction_type,
            "explanation": request.explanation,
            "status": request.status,
            "created_at": now,
            "updated_at": now,
        },
    )

    db.commit()

    return {
        "message": "Correction saved successfully.",
        "correction": {
            "id": correction_id,
            "question": question,
            "status": request.status,
        },
    }


@router.post("/sample")
def create_sample_correction(db: Session = Depends(get_db)) -> dict[str, Any]:
    ensure_corrections_table(db)

    organization = get_or_create_demo_organization(db)

    correction_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    db.execute(
        text(
            f"""
            INSERT INTO {TABLE_NAME} (
                id,
                organization_id,
                question,
                wrong_sql,
                corrected_sql,
                correction_type,
                explanation,
                status,
                created_at,
                updated_at
            )
            VALUES (
                :id,
                :organization_id,
                :question,
                :wrong_sql,
                :corrected_sql,
                :correction_type,
                :explanation,
                :status,
                :created_at,
                :updated_at
            )
            """
        ),
        {
            "id": correction_id,
            "organization_id": organization.id,
            "question": "Show top 10 candidates by total votes",
            "wrong_sql": 'SELECT "Candidate", CAST("Total Votes" AS BIGINT) FROM uploaded_data ORDER BY "Total Votes" DESC LIMIT 10',
            "corrected_sql": 'SELECT "Candidate", TRY_CAST(REPLACE(REPLACE("Total Votes", \',\', \'\'), \'-\', NULL) AS BIGINT) AS "Total Votes" FROM uploaded_data ORDER BY TRY_CAST(REPLACE(REPLACE("Total Votes", \',\', \'\'), \'-\', NULL) AS BIGINT) DESC LIMIT 10',
            "correction_type": "sql",
            "explanation": "Use TRY_CAST instead of CAST because Total Votes can contain '-' or text values.",
            "status": "active",
            "created_at": now,
            "updated_at": now,
        },
    )

    db.commit()

    return {
        "message": "Sample correction saved successfully.",
        "correction": {
            "id": correction_id,
            "status": "active",
        },
    }


@router.delete("/{correction_id}")
def delete_correction(
    correction_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_corrections_table(db)

    result = db.execute(
        text(
            f"""
            DELETE FROM {TABLE_NAME}
            WHERE id = :correction_id
            """
        ),
        {
            "correction_id": correction_id,
        },
    )

    db.commit()

    if result.rowcount == 0:
        raise HTTPException(
            status_code=404,
            detail="Correction not found.",
        )

    return {
        "message": "Correction deleted successfully.",
    }