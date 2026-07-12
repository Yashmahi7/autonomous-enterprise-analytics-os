import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.organization import Organization


router = APIRouter(
    prefix="/reports",
    tags=["Reports"],
)


REPORT_TABLE = "generated_report_items"
REPORT_FOLDER = Path("storage/reports")
REPORT_FOLDER.mkdir(parents=True, exist_ok=True)


class GenerateDashboardReportRequest(BaseModel):
    dashboard_id: str
    report_name: str
    report_type: str = "html"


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


def ensure_reports_table(db: Session) -> None:
    db.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS {REPORT_TABLE} (
                id TEXT PRIMARY KEY,
                organization_id TEXT,
                dashboard_id TEXT,
                report_name TEXT,
                report_type TEXT,
                file_path TEXT,
                status TEXT,
                created_at TEXT
            )
            """
        )
    )

    db.commit()


def safe_json(value: Any) -> dict:
    if value is None:
        return {}

    if isinstance(value, dict):
        return value

    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return {}

    return {}


def get_dashboard(db: Session, dashboard_id: str) -> dict[str, Any] | None:
    dashboard = db.execute(
        text(
            """
            SELECT
                id,
                organization_id,
                name,
                description,
                status,
                created_at
            FROM dashboards
            WHERE id = :dashboard_id
            LIMIT 1
            """
        ),
        {
            "dashboard_id": dashboard_id,
        },
    ).mappings().first()

    if not dashboard:
        return None

    return dict(dashboard)


def get_dashboard_widgets(db: Session, dashboard_id: str) -> list[dict[str, Any]]:
    widgets = db.execute(
        text(
            """
            SELECT
                id,
                title,
                widget_type,
                description,
                data_config,
                visualization_config,
                position_x,
                position_y,
                width,
                height,
                status
            FROM dashboard_widgets
            WHERE dashboard_id = :dashboard_id
            ORDER BY sort_order ASC
            """
        ),
        {
            "dashboard_id": dashboard_id,
        },
    ).mappings().all()

    return [dict(widget) for widget in widgets]


def html_escape(value: Any) -> str:
    text_value = str(value)

    return (
        text_value
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def create_result_table_html(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "<p class='muted'>No saved result data available.</p>"

    columns = list(rows[0].keys())

    header_html = "".join(
        f"<th>{html_escape(column)}</th>"
        for column in columns
    )

    body_html = ""

    for row in rows[:20]:
        body_html += "<tr>"

        for column in columns:
            body_html += f"<td>{html_escape(row.get(column, ''))}</td>"

        body_html += "</tr>"

    return f"""
    <table>
        <thead>
            <tr>{header_html}</tr>
        </thead>
        <tbody>
            {body_html}
        </tbody>
    </table>
    """


def build_dashboard_report_html(
    dashboard: dict[str, Any],
    widgets: list[dict[str, Any]],
) -> str:
    widget_sections = ""

    for widget in widgets:
        data_config = safe_json(widget.get("data_config"))
        result_preview = data_config.get("result_preview", [])
        generated_sql = data_config.get("generated_sql")

        widget_sections += f"""
        <section class="widget">
            <h2>{html_escape(widget.get("title", "Untitled Widget"))}</h2>
            <p><strong>Type:</strong> {html_escape(widget.get("widget_type", "-"))}</p>
            <p><strong>Status:</strong> {html_escape(widget.get("status", "-"))}</p>
            <p>{html_escape(widget.get("description") or "")}</p>

            <h3>Saved Result Preview</h3>
            {create_result_table_html(result_preview)}

            <h3>Generated SQL</h3>
            <pre>{html_escape(generated_sql or "No SQL saved for this widget.")}</pre>
        </section>
        """

    if not widget_sections:
        widget_sections = "<p>No widgets available in this dashboard.</p>"

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <title>{html_escape(dashboard["name"])}</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                margin: 40px;
                background: #f7f9fc;
                color: #1f2937;
            }}
            .container {{
                max-width: 1100px;
                margin: auto;
                background: white;
                padding: 32px;
                border-radius: 12px;
                box-shadow: 0 8px 24px rgba(0, 0, 0, 0.08);
            }}
            h1 {{
                color: #111827;
                margin-bottom: 8px;
            }}
            h2 {{
                color: #1f2937;
                margin-top: 0;
            }}
            h3 {{
                color: #374151;
                margin-bottom: 8px;
            }}
            .muted {{
                color: #6b7280;
            }}
            .widget {{
                border: 1px solid #e5e7eb;
                border-radius: 10px;
                padding: 20px;
                margin-top: 24px;
                background: #ffffff;
            }}
            table {{
                border-collapse: collapse;
                width: 100%;
                margin-top: 10px;
                margin-bottom: 16px;
                font-size: 14px;
            }}
            th {{
                background: #eef2ff;
                text-align: left;
                padding: 10px;
                border: 1px solid #d1d5db;
            }}
            td {{
                padding: 10px;
                border: 1px solid #e5e7eb;
            }}
            pre {{
                background: #111827;
                color: #e5e7eb;
                padding: 16px;
                border-radius: 8px;
                overflow-x: auto;
                font-size: 13px;
            }}
            .summary {{
                background: #eff6ff;
                padding: 16px;
                border-radius: 10px;
                margin-top: 20px;
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>{html_escape(dashboard["name"])}</h1>
            <p class="muted">{html_escape(dashboard.get("description") or "")}</p>

            <div class="summary">
                <p><strong>Total Widgets:</strong> {len(widgets)}</p>
                <p><strong>Generated At:</strong> {datetime.utcnow().isoformat()}</p>
            </div>

            {widget_sections}
        </div>
    </body>
    </html>
    """


@router.get("")
def list_reports(db: Session = Depends(get_db)) -> dict[str, Any]:
    ensure_reports_table(db)

    rows = db.execute(
        text(
            f"""
            SELECT
                id,
                organization_id,
                dashboard_id,
                report_name,
                report_type,
                file_path,
                status,
                created_at
            FROM {REPORT_TABLE}
            ORDER BY created_at DESC
            """
        )
    ).mappings().all()

    return {
        "total": len(rows),
        "reports": [dict(row) for row in rows],
    }


@router.post("/generate-dashboard")
def generate_dashboard_report(
    request: GenerateDashboardReportRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_reports_table(db)

    organization = get_or_create_demo_organization(db)

    dashboard = get_dashboard(
        db=db,
        dashboard_id=request.dashboard_id,
    )

    if not dashboard:
        raise HTTPException(
            status_code=404,
            detail="Dashboard not found.",
        )

    widgets = get_dashboard_widgets(
        db=db,
        dashboard_id=request.dashboard_id,
    )

    report_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    safe_report_name = (
        request.report_name.strip()
        .replace(" ", "_")
        .replace("/", "_")
        .replace("\\", "_")
    )

    if not safe_report_name:
        safe_report_name = "dashboard_report"

    file_name = f"{safe_report_name}_{report_id}.html"
    file_path = REPORT_FOLDER / file_name

    html_content = build_dashboard_report_html(
        dashboard=dashboard,
        widgets=widgets,
    )

    file_path.write_text(
        html_content,
        encoding="utf-8",
    )

    db.execute(
        text(
            f"""
            INSERT INTO {REPORT_TABLE} (
                id,
                organization_id,
                dashboard_id,
                report_name,
                report_type,
                file_path,
                status,
                created_at
            )
            VALUES (
                :id,
                :organization_id,
                :dashboard_id,
                :report_name,
                :report_type,
                :file_path,
                :status,
                :created_at
            )
            """
        ),
        {
            "id": report_id,
            "organization_id": organization.id,
            "dashboard_id": request.dashboard_id,
            "report_name": request.report_name,
            "report_type": request.report_type,
            "file_path": str(file_path),
            "status": "generated",
            "created_at": now,
        },
    )

    db.commit()

    return {
        "message": "Dashboard report generated successfully.",
        "report": {
            "id": report_id,
            "report_name": request.report_name,
            "report_type": request.report_type,
            "file_path": str(file_path),
            "status": "generated",
            "created_at": now,
        },
    }


@router.get("/{report_id}/download")
def download_report(
    report_id: str,
    db: Session = Depends(get_db),
) -> FileResponse:
    ensure_reports_table(db)

    report = db.execute(
        text(
            f"""
            SELECT file_path, report_name
            FROM {REPORT_TABLE}
            WHERE id = :report_id
            LIMIT 1
            """
        ),
        {
            "report_id": report_id,
        },
    ).mappings().first()

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Report not found.",
        )

    file_path = Path(report["file_path"])

    if not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Report file not found.",
        )

    return FileResponse(
        path=file_path,
        filename=file_path.name,
        media_type="text/html",
    )


@router.delete("/{report_id}")
def delete_report(
    report_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_reports_table(db)

    report = db.execute(
        text(
            f"""
            SELECT file_path
            FROM {REPORT_TABLE}
            WHERE id = :report_id
            LIMIT 1
            """
        ),
        {
            "report_id": report_id,
        },
    ).mappings().first()

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Report not found.",
        )

    file_path = Path(report["file_path"])

    if file_path.exists():
        file_path.unlink()

    db.execute(
        text(
            f"""
            DELETE FROM {REPORT_TABLE}
            WHERE id = :report_id
            """
        ),
        {
            "report_id": report_id,
        },
    )

    db.commit()

    return {
        "message": "Report deleted successfully.",
    }