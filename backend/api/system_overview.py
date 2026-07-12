from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from backend.database.session import engine, get_db


router = APIRouter(
    prefix="/system-overview",
    tags=["System Overview"],
)


def table_exists(table_name: str) -> bool:
    inspector = inspect(engine)
    return table_name in inspector.get_table_names()


def count_rows(
    db: Session,
    table_name: str,
) -> int:
    if not table_exists(table_name):
        return 0

    try:
        result = db.execute(
            text(f"SELECT COUNT(*) FROM {table_name}")
        ).scalar()

        return int(result or 0)

    except Exception:
        return 0


@router.get("")
def get_system_overview(db: Session = Depends(get_db)) -> dict[str, Any]:
    inspector = inspect(engine)
    tables = inspector.get_table_names()

    return {
        "status": "healthy",
        "database": {
            "total_tables": len(tables),
            "tables": sorted(tables),
        },
        "counts": {
            "datasets": count_rows(db, "datasets"),
            "data_sources": count_rows(db, "data_sources"),
            "dashboards": count_rows(db, "dashboards"),
            "dashboard_widgets": count_rows(db, "dashboard_widgets"),
            "metrics": count_rows(db, "metric_catalog_items"),
            "reports": count_rows(db, "generated_report_items"),
            "approvals": count_rows(db, "approval_center_items"),
            "corrections": count_rows(db, "correction_center_items"),
            "questions": count_rows(db, "questions"),
            "query_runs": count_rows(db, "query_runs"),
        },
        "features": [
            {
                "name": "Data Sources",
                "status": "completed",
                "description": "Upload CSV and Excel datasets.",
            },
            {
                "name": "Ask Data",
                "status": "completed",
                "description": "Ask questions and generate SQL using Gemini.",
            },
            {
                "name": "Dashboards",
                "status": "completed",
                "description": "Save results and render charts.",
            },
            {
                "name": "Metric Catalog",
                "status": "completed",
                "description": "Define reusable business metrics.",
            },
            {
                "name": "Approvals",
                "status": "completed",
                "description": "Approve or reject analytics requests.",
            },
            {
                "name": "Reports",
                "status": "completed",
                "description": "Generate downloadable HTML reports.",
            },
            {
                "name": "Analytics Center",
                "status": "completed",
                "description": "View dataset summary and anomaly detection.",
            },
            {
                "name": "Forecasting",
                "status": "completed",
                "description": "Generate simple numeric forecasts.",
            },
            {
                "name": "Corrections Center",
                "status": "completed",
                "description": "Store corrections and reuse them in Ask Data.",
            },
        ],
    }