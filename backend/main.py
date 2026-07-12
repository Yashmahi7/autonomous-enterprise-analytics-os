from fastapi import FastAPI
from sqlalchemy import inspect

from backend.api.analytics_center import router as analytics_center_router
from backend.api.approvals import router as approvals_router
from backend.api.corrections_center import router as corrections_center_router
from backend.api.dashboards import router as dashboards_router
from backend.api.database_connectors import router as database_connectors_router
from backend.api.forecasting_center import router as forecasting_center_router
from backend.api.metrics import router as metrics_router
from backend.api.questions import router as questions_router
from backend.api.reports import router as reports_router
from backend.api.security_center import router as security_center_router
from backend.api.sources import router as sources_router
from backend.api.system_overview import router as system_overview_router
from backend.database.session import engine

import backend.models  # noqa: F401


app = FastAPI(
    title="Autonomous Enterprise Analytics OS",
    description=(
        "Backend API for enterprise analytics, metadata, SQL generation, "
        "dashboards, metrics, approvals, reports, analytics, forecasting, "
        "corrections, database connectors, security and system overview."
    ),
    version="0.1.0",
)


app.include_router(sources_router)
app.include_router(questions_router)
app.include_router(dashboards_router)
app.include_router(metrics_router)
app.include_router(approvals_router)
app.include_router(reports_router)
app.include_router(analytics_center_router)
app.include_router(forecasting_center_router)
app.include_router(corrections_center_router)
app.include_router(database_connectors_router)
app.include_router(security_center_router)
app.include_router(system_overview_router)


@app.get("/")
def root() -> dict:
    return {
        "message": "Autonomous Enterprise Analytics OS API is running",
        "status": "ok",
    }


@app.get("/health")
def health_check() -> dict:
    return {
        "status": "healthy",
    }


@app.get("/metadata/tables")
def get_metadata_tables() -> dict:
    inspector = inspect(engine)
    tables = inspector.get_table_names()

    return {
        "total_tables": len(tables),
        "tables": sorted(tables),
    }