import uuid
from datetime import datetime
from typing import Any
from urllib.parse import quote_plus

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.organization import Organization


router = APIRouter(
    prefix="/database-connectors",
    tags=["Database Connectors"],
)


TABLE_NAME = "database_connector_items"


class CreateDatabaseConnectorRequest(BaseModel):
    name: str
    database_type: str = "sqlite"
    connection_url: str | None = None
    host: str | None = None
    port: int | None = None
    database_name: str | None = None
    username: str | None = None
    password: str | None = None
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


def ensure_connectors_table(db: Session) -> None:
    db.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                id TEXT PRIMARY KEY,
                organization_id TEXT,
                name TEXT NOT NULL,
                database_type TEXT,
                connection_url TEXT,
                host TEXT,
                port INTEGER,
                database_name TEXT,
                username TEXT,
                password TEXT,
                status TEXT,
                last_test_status TEXT,
                last_error TEXT,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
    )

    db.commit()


def mask_connection_url(connection_url: str | None) -> str | None:
    if not connection_url:
        return None

    if "@" not in connection_url:
        return connection_url

    try:
        prefix, rest = connection_url.split("://", 1)
        credentials, host_part = rest.split("@", 1)

        if ":" in credentials:
            username = credentials.split(":", 1)[0]
            return f"{prefix}://{username}:****@{host_part}"

        return f"{prefix}://****@{host_part}"

    except Exception:
        return "****"


def build_connection_url(connector: dict[str, Any]) -> str:
    if connector.get("connection_url"):
        return connector["connection_url"]

    database_type = connector.get("database_type")

    if database_type == "sqlite":
        database_name = connector.get("database_name") or "storage/metadata.db"
        return f"sqlite:///{database_name}"

    host = connector.get("host") or "localhost"
    username = quote_plus(connector.get("username") or "")
    password = quote_plus(connector.get("password") or "")
    database_name = connector.get("database_name") or ""

    if database_type == "postgresql":
        port = connector.get("port") or 5432
        return f"postgresql+psycopg2://{username}:{password}@{host}:{port}/{database_name}"

    if database_type == "mysql":
        port = connector.get("port") or 3306
        return f"mysql+pymysql://{username}:{password}@{host}:{port}/{database_name}"

    raise HTTPException(
        status_code=400,
        detail="Unsupported database type.",
    )


def get_connector_by_id(
    db: Session,
    connector_id: str,
) -> dict[str, Any] | None:
    row = db.execute(
        text(
            f"""
            SELECT
                id,
                organization_id,
                name,
                database_type,
                connection_url,
                host,
                port,
                database_name,
                username,
                password,
                status,
                last_test_status,
                last_error,
                created_at,
                updated_at
            FROM {TABLE_NAME}
            WHERE id = :connector_id
            LIMIT 1
            """
        ),
        {
            "connector_id": connector_id,
        },
    ).mappings().first()

    if not row:
        return None

    return dict(row)


def connector_response(connector: dict[str, Any]) -> dict[str, Any]:
    cleaned = connector.copy()
    cleaned["password"] = "****" if cleaned.get("password") else None
    cleaned["connection_url"] = mask_connection_url(cleaned.get("connection_url"))
    return cleaned


@router.get("")
def list_connectors(db: Session = Depends(get_db)) -> dict[str, Any]:
    ensure_connectors_table(db)

    rows = db.execute(
        text(
            f"""
            SELECT
                id,
                organization_id,
                name,
                database_type,
                connection_url,
                host,
                port,
                database_name,
                username,
                password,
                status,
                last_test_status,
                last_error,
                created_at,
                updated_at
            FROM {TABLE_NAME}
            ORDER BY created_at DESC
            """
        )
    ).mappings().all()

    connectors = [
        connector_response(dict(row))
        for row in rows
    ]

    return {
        "total": len(connectors),
        "connectors": connectors,
    }


@router.post("")
def create_connector(
    request: CreateDatabaseConnectorRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_connectors_table(db)

    organization = get_or_create_demo_organization(db)

    connector_name = request.name.strip()

    if not connector_name:
        raise HTTPException(
            status_code=400,
            detail="Connector name is required.",
        )

    if request.database_type not in ["sqlite", "postgresql", "mysql"]:
        raise HTTPException(
            status_code=400,
            detail="Database type must be sqlite, postgresql, or mysql.",
        )

    connector_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    db.execute(
        text(
            f"""
            INSERT INTO {TABLE_NAME} (
                id,
                organization_id,
                name,
                database_type,
                connection_url,
                host,
                port,
                database_name,
                username,
                password,
                status,
                last_test_status,
                last_error,
                created_at,
                updated_at
            )
            VALUES (
                :id,
                :organization_id,
                :name,
                :database_type,
                :connection_url,
                :host,
                :port,
                :database_name,
                :username,
                :password,
                :status,
                :last_test_status,
                :last_error,
                :created_at,
                :updated_at
            )
            """
        ),
        {
            "id": connector_id,
            "organization_id": organization.id,
            "name": connector_name,
            "database_type": request.database_type,
            "connection_url": request.connection_url,
            "host": request.host,
            "port": request.port,
            "database_name": request.database_name,
            "username": request.username,
            "password": request.password,
            "status": request.status,
            "last_test_status": "not_tested",
            "last_error": None,
            "created_at": now,
            "updated_at": now,
        },
    )

    db.commit()

    return {
        "message": "Database connector created successfully.",
        "connector": {
            "id": connector_id,
            "name": connector_name,
            "database_type": request.database_type,
            "status": request.status,
        },
    }


@router.post("/sample-local")
def create_sample_local_connector(db: Session = Depends(get_db)) -> dict[str, Any]:
    ensure_connectors_table(db)

    organization = get_or_create_demo_organization(db)

    connector_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    db.execute(
        text(
            f"""
            INSERT INTO {TABLE_NAME} (
                id,
                organization_id,
                name,
                database_type,
                connection_url,
                host,
                port,
                database_name,
                username,
                password,
                status,
                last_test_status,
                last_error,
                created_at,
                updated_at
            )
            VALUES (
                :id,
                :organization_id,
                :name,
                :database_type,
                :connection_url,
                :host,
                :port,
                :database_name,
                :username,
                :password,
                :status,
                :last_test_status,
                :last_error,
                :created_at,
                :updated_at
            )
            """
        ),
        {
            "id": connector_id,
            "organization_id": organization.id,
            "name": "Local Metadata Database",
            "database_type": "sqlite",
            "connection_url": "sqlite:///storage/metadata.db",
            "host": None,
            "port": None,
            "database_name": "storage/metadata.db",
            "username": None,
            "password": None,
            "status": "active",
            "last_test_status": "not_tested",
            "last_error": None,
            "created_at": now,
            "updated_at": now,
        },
    )

    db.commit()

    return {
        "message": "Sample local database connector created successfully.",
        "connector": {
            "id": connector_id,
            "name": "Local Metadata Database",
            "database_type": "sqlite",
        },
    }


@router.post("/{connector_id}/test")
def test_connector(
    connector_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_connectors_table(db)

    connector = get_connector_by_id(
        db=db,
        connector_id=connector_id,
    )

    if not connector:
        raise HTTPException(
            status_code=404,
            detail="Connector not found.",
        )

    now = datetime.utcnow().isoformat()

    try:
        connection_url = build_connection_url(connector)
        engine = create_engine(connection_url)

        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        db.execute(
            text(
                f"""
                UPDATE {TABLE_NAME}
                SET
                    last_test_status = 'success',
                    last_error = NULL,
                    updated_at = :updated_at
                WHERE id = :connector_id
                """
            ),
            {
                "connector_id": connector_id,
                "updated_at": now,
            },
        )

        db.commit()

        return {
            "message": "Connection test successful.",
            "status": "success",
        }

    except Exception as error:
        db.execute(
            text(
                f"""
                UPDATE {TABLE_NAME}
                SET
                    last_test_status = 'failed',
                    last_error = :last_error,
                    updated_at = :updated_at
                WHERE id = :connector_id
                """
            ),
            {
                "connector_id": connector_id,
                "last_error": str(error),
                "updated_at": now,
            },
        )

        db.commit()

        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


@router.get("/{connector_id}/tables")
def list_connector_tables(
    connector_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_connectors_table(db)

    connector = get_connector_by_id(
        db=db,
        connector_id=connector_id,
    )

    if not connector:
        raise HTTPException(
            status_code=404,
            detail="Connector not found.",
        )

    try:
        connection_url = build_connection_url(connector)
        engine = create_engine(connection_url)
        inspector = inspect(engine)
        tables = inspector.get_table_names()

        return {
            "connector": connector_response(connector),
            "total_tables": len(tables),
            "tables": tables,
        }

    except Exception as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


@router.delete("/{connector_id}")
def delete_connector(
    connector_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_connectors_table(db)

    result = db.execute(
        text(
            f"""
            DELETE FROM {TABLE_NAME}
            WHERE id = :connector_id
            """
        ),
        {
            "connector_id": connector_id,
        },
    )

    db.commit()

    if result.rowcount == 0:
        raise HTTPException(
            status_code=404,
            detail="Connector not found.",
        )

    return {
        "message": "Database connector deleted successfully.",
    }