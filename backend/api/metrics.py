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
    prefix="/metrics",
    tags=["Metric Catalog"],
)


TABLE_NAME = "metric_catalog_items"


class CreateMetricRequest(BaseModel):
    name: str
    display_name: str | None = None
    description: str | None = None
    formula: str | None = None
    metric_type: str = "business"
    aggregation_type: str | None = None
    source_column: str | None = None
    business_definition: str | None = None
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


def ensure_metric_catalog_table(db: Session) -> None:
    db.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                id TEXT PRIMARY KEY,
                organization_id TEXT,
                name TEXT NOT NULL,
                display_name TEXT,
                description TEXT,
                formula TEXT,
                metric_type TEXT,
                aggregation_type TEXT,
                source_column TEXT,
                business_definition TEXT,
                status TEXT,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
    )

    db.commit()


def sample_election_metrics() -> list[dict[str, Any]]:
    return [
        {
            "name": "total_votes",
            "display_name": "Total Votes",
            "description": "Total number of votes counted in the selected dataset.",
            "formula": 'SUM("Total Votes")',
            "metric_type": "business",
            "aggregation_type": "SUM",
            "source_column": "Total Votes",
            "business_definition": "Measures total votes received across candidates, parties, states, or constituencies.",
            "status": "active",
        },
        {
            "name": "winning_candidate",
            "display_name": "Winning Candidate",
            "description": "Candidate with the highest total votes.",
            "formula": 'ORDER BY "Total Votes" DESC LIMIT 1',
            "metric_type": "business",
            "aggregation_type": "RANK",
            "source_column": "Candidate",
            "business_definition": "Identifies the candidate ranked number one by total votes.",
            "status": "active",
        },
        {
            "name": "party_wise_votes",
            "display_name": "Party-wise Votes",
            "description": "Total votes grouped by party.",
            "formula": 'SUM("Total Votes") GROUP BY "Party"',
            "metric_type": "business",
            "aggregation_type": "SUM",
            "source_column": "Party",
            "business_definition": "Shows how many votes each political party received.",
            "status": "active",
        },
        {
            "name": "total_candidates",
            "display_name": "Total Candidates",
            "description": "Number of candidates in the dataset.",
            "formula": 'COUNT(DISTINCT "Candidate")',
            "metric_type": "business",
            "aggregation_type": "COUNT DISTINCT",
            "source_column": "Candidate",
            "business_definition": "Counts unique candidates in the election dataset.",
            "status": "active",
        },
        {
            "name": "vote_share_percentage",
            "display_name": "Vote Share %",
            "description": "Candidate or party votes as a percentage of total votes.",
            "formula": '("Total Votes" / SUM("Total Votes")) * 100',
            "metric_type": "calculated",
            "aggregation_type": "PERCENTAGE",
            "source_column": "Total Votes",
            "business_definition": "Explains what percentage of total votes belongs to a candidate, party, or group.",
            "status": "active",
        },
    ]


def metric_exists(db: Session, metric_name: str) -> bool:
    row = db.execute(
        text(
            f"""
            SELECT id
            FROM {TABLE_NAME}
            WHERE LOWER(name) = LOWER(:name)
            LIMIT 1
            """
        ),
        {
            "name": metric_name,
        },
    ).first()

    return row is not None


def insert_metric(
    db: Session,
    organization_id: str,
    metric: dict[str, Any],
) -> str:
    metric_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    db.execute(
        text(
            f"""
            INSERT INTO {TABLE_NAME} (
                id,
                organization_id,
                name,
                display_name,
                description,
                formula,
                metric_type,
                aggregation_type,
                source_column,
                business_definition,
                status,
                created_at,
                updated_at
            )
            VALUES (
                :id,
                :organization_id,
                :name,
                :display_name,
                :description,
                :formula,
                :metric_type,
                :aggregation_type,
                :source_column,
                :business_definition,
                :status,
                :created_at,
                :updated_at
            )
            """
        ),
        {
            "id": metric_id,
            "organization_id": organization_id,
            "name": metric["name"],
            "display_name": metric.get("display_name") or metric["name"],
            "description": metric.get("description"),
            "formula": metric.get("formula"),
            "metric_type": metric.get("metric_type", "business"),
            "aggregation_type": metric.get("aggregation_type"),
            "source_column": metric.get("source_column"),
            "business_definition": metric.get("business_definition"),
            "status": metric.get("status", "active"),
            "created_at": now,
            "updated_at": now,
        },
    )

    return metric_id


@router.get("")
def list_metrics(db: Session = Depends(get_db)) -> dict[str, Any]:
    ensure_metric_catalog_table(db)

    rows = db.execute(
        text(
            f"""
            SELECT
                id,
                organization_id,
                name,
                display_name,
                description,
                formula,
                metric_type,
                aggregation_type,
                source_column,
                business_definition,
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
        "metrics": [dict(row) for row in rows],
    }


@router.post("")
def create_metric(
    request: CreateMetricRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_metric_catalog_table(db)

    organization = get_or_create_demo_organization(db)

    metric_name = request.name.strip()

    if not metric_name:
        raise HTTPException(
            status_code=400,
            detail="Metric name is required.",
        )

    if metric_exists(db, metric_name):
        raise HTTPException(
            status_code=400,
            detail="Metric with this name already exists.",
        )

    metric_id = insert_metric(
        db=db,
        organization_id=organization.id,
        metric={
            "name": metric_name,
            "display_name": request.display_name or metric_name,
            "description": request.description,
            "formula": request.formula,
            "metric_type": request.metric_type,
            "aggregation_type": request.aggregation_type,
            "source_column": request.source_column,
            "business_definition": request.business_definition,
            "status": request.status,
        },
    )

    db.commit()

    return {
        "message": "Metric created successfully.",
        "metric": {
            "id": metric_id,
            "name": metric_name,
            "display_name": request.display_name or metric_name,
            "status": request.status,
        },
    }


@router.post("/seed-election")
def seed_election_metrics(db: Session = Depends(get_db)) -> dict[str, Any]:
    ensure_metric_catalog_table(db)

    organization = get_or_create_demo_organization(db)

    created_count = 0
    skipped_count = 0

    for metric in sample_election_metrics():
        if metric_exists(db, metric["name"]):
            skipped_count += 1
            continue

        insert_metric(
            db=db,
            organization_id=organization.id,
            metric=metric,
        )

        created_count += 1

    db.commit()

    return {
        "message": "Sample election metrics processed successfully.",
        "created": created_count,
        "skipped_existing": skipped_count,
    }


@router.delete("/{metric_id}")
def delete_metric(
    metric_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_metric_catalog_table(db)

    result = db.execute(
        text(
            f"""
            DELETE FROM {TABLE_NAME}
            WHERE id = :metric_id
            """
        ),
        {
            "metric_id": metric_id,
        },
    )

    db.commit()

    if result.rowcount == 0:
        raise HTTPException(
            status_code=404,
            detail="Metric not found.",
        )

    return {
        "message": "Metric deleted successfully.",
    }