from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.dashboard import Dashboard
from backend.models.dashboard_widget import DashboardWidget
from backend.models.organization import Organization


router = APIRouter(
    prefix="/dashboards",
    tags=["Dashboards"],
)


class CreateDashboardRequest(BaseModel):
    name: str
    description: str | None = None


class CreateWidgetRequest(BaseModel):
    dashboard_id: str
    title: str
    widget_type: str = "chart"
    description: str | None = None
    data_config: dict[str, Any] | None = None
    visualization_config: dict[str, Any] | None = None
    position_x: int = 0
    position_y: int = 0
    width: int = 4
    height: int = 3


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


@router.post("")
def create_dashboard(
    request: CreateDashboardRequest,
    db: Session = Depends(get_db),
) -> dict:
    organization = get_or_create_demo_organization(db)

    existing_dashboard = (
        db.query(Dashboard)
        .filter(
            Dashboard.organization_id == organization.id,
            Dashboard.name == request.name,
        )
        .first()
    )

    if existing_dashboard:
        raise HTTPException(
            status_code=400,
            detail="Dashboard with this name already exists.",
        )

    dashboard = Dashboard(
        organization_id=organization.id,
        name=request.name,
        description=request.description,
        created_by=None,
        layout_config={},
        status="active",
    )

    db.add(dashboard)
    db.commit()
    db.refresh(dashboard)

    return {
        "message": "Dashboard created successfully.",
        "dashboard": {
            "id": dashboard.id,
            "name": dashboard.name,
            "description": dashboard.description,
            "status": dashboard.status,
            "created_at": dashboard.created_at.isoformat(),
        },
    }


@router.get("")
def list_dashboards(db: Session = Depends(get_db)) -> dict:
    dashboards = (
        db.query(Dashboard)
        .order_by(Dashboard.created_at.desc())
        .all()
    )

    return {
        "total": len(dashboards),
        "dashboards": [
            {
                "id": dashboard.id,
                "name": dashboard.name,
                "description": dashboard.description,
                "status": dashboard.status,
                "created_at": dashboard.created_at.isoformat(),
            }
            for dashboard in dashboards
        ],
    }


@router.get("/{dashboard_id}")
def get_dashboard(
    dashboard_id: str,
    db: Session = Depends(get_db),
) -> dict:
    dashboard = (
        db.query(Dashboard)
        .filter(Dashboard.id == dashboard_id)
        .first()
    )

    if not dashboard:
        raise HTTPException(
            status_code=404,
            detail="Dashboard not found.",
        )

    widgets = (
        db.query(DashboardWidget)
        .filter(DashboardWidget.dashboard_id == dashboard.id)
        .order_by(DashboardWidget.sort_order.asc())
        .all()
    )

    return {
        "dashboard": {
            "id": dashboard.id,
            "name": dashboard.name,
            "description": dashboard.description,
            "status": dashboard.status,
            "created_at": dashboard.created_at.isoformat(),
        },
        "widgets": [
            {
                "id": widget.id,
                "title": widget.title,
                "widget_type": widget.widget_type,
                "description": widget.description,
                "data_config": widget.data_config,
                "visualization_config": widget.visualization_config,
                "position_x": widget.position_x,
                "position_y": widget.position_y,
                "width": widget.width,
                "height": widget.height,
                "status": widget.status,
            }
            for widget in widgets
        ],
    }


@router.post("/widgets")
def create_dashboard_widget(
    request: CreateWidgetRequest,
    db: Session = Depends(get_db),
) -> dict:
    dashboard = (
        db.query(Dashboard)
        .filter(Dashboard.id == request.dashboard_id)
        .first()
    )

    if not dashboard:
        raise HTTPException(
            status_code=404,
            detail="Dashboard not found.",
        )

    widget_count = (
        db.query(DashboardWidget)
        .filter(DashboardWidget.dashboard_id == dashboard.id)
        .count()
    )

    widget = DashboardWidget(
        organization_id=dashboard.organization_id,
        dashboard_id=dashboard.id,
        query_run_id=None,
        metric_id=None,
        title=request.title,
        widget_type=request.widget_type,
        description=request.description,
        data_config=request.data_config or {},
        visualization_config=request.visualization_config or {},
        position_x=request.position_x,
        position_y=request.position_y,
        width=request.width,
        height=request.height,
        sort_order=widget_count + 1,
        status="active",
    )

    db.add(widget)
    db.commit()
    db.refresh(widget)

    return {
        "message": "Dashboard widget created successfully.",
        "widget": {
            "id": widget.id,
            "title": widget.title,
            "widget_type": widget.widget_type,
            "dashboard_id": widget.dashboard_id,
        },
    }