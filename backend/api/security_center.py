import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.database.session import get_db


router = APIRouter(
    prefix="/security-center",
    tags=["Security Center"],
)


USERS_TABLE = "security_user_items_v2"
ROLES_TABLE = "security_role_items_v2"


class CreateRoleRequest(BaseModel):
    role_name: str
    description: str | None = None
    can_upload_data: bool = False
    can_ask_data: bool = True
    can_create_dashboard: bool = False
    can_manage_metrics: bool = False
    can_approve_requests: bool = False
    can_generate_reports: bool = False
    can_manage_connectors: bool = False
    can_manage_security: bool = False
    status: str = "active"


class CreateUserRequest(BaseModel):
    full_name: str
    email: str
    role_name: str = "Viewer"
    status: str = "active"


def ensure_security_tables(db: Session) -> None:
    db.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS {ROLES_TABLE} (
                id TEXT PRIMARY KEY,
                role_name TEXT NOT NULL,
                description TEXT,
                can_upload_data INTEGER,
                can_ask_data INTEGER,
                can_create_dashboard INTEGER,
                can_manage_metrics INTEGER,
                can_approve_requests INTEGER,
                can_generate_reports INTEGER,
                can_manage_connectors INTEGER,
                can_manage_security INTEGER,
                status TEXT,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
    )

    db.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS {USERS_TABLE} (
                id TEXT PRIMARY KEY,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL,
                role_name TEXT,
                status TEXT,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
    )

    db.commit()


def bool_to_int(value: bool) -> int:
    return 1 if value else 0


def row_to_role(row: Any) -> dict[str, Any]:
    data = dict(row)

    permission_columns = [
        "can_upload_data",
        "can_ask_data",
        "can_create_dashboard",
        "can_manage_metrics",
        "can_approve_requests",
        "can_generate_reports",
        "can_manage_connectors",
        "can_manage_security",
    ]

    for column in permission_columns:
        data[column] = bool(data.get(column))

    return data


def role_exists(db: Session, role_name: str) -> bool:
    row = db.execute(
        text(
            f"""
            SELECT id
            FROM {ROLES_TABLE}
            WHERE LOWER(role_name) = LOWER(:role_name)
            LIMIT 1
            """
        ),
        {"role_name": role_name},
    ).first()

    return row is not None


def user_exists(db: Session, email: str) -> bool:
    row = db.execute(
        text(
            f"""
            SELECT id
            FROM {USERS_TABLE}
            WHERE LOWER(email) = LOWER(:email)
            LIMIT 1
            """
        ),
        {"email": email},
    ).first()

    return row is not None


def insert_role(db: Session, role: dict[str, Any]) -> str:
    role_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    db.execute(
        text(
            f"""
            INSERT INTO {ROLES_TABLE} (
                id,
                role_name,
                description,
                can_upload_data,
                can_ask_data,
                can_create_dashboard,
                can_manage_metrics,
                can_approve_requests,
                can_generate_reports,
                can_manage_connectors,
                can_manage_security,
                status,
                created_at,
                updated_at
            )
            VALUES (
                :id,
                :role_name,
                :description,
                :can_upload_data,
                :can_ask_data,
                :can_create_dashboard,
                :can_manage_metrics,
                :can_approve_requests,
                :can_generate_reports,
                :can_manage_connectors,
                :can_manage_security,
                :status,
                :created_at,
                :updated_at
            )
            """
        ),
        {
            "id": role_id,
            "role_name": role["role_name"],
            "description": role.get("description"),
            "can_upload_data": bool_to_int(role.get("can_upload_data", False)),
            "can_ask_data": bool_to_int(role.get("can_ask_data", True)),
            "can_create_dashboard": bool_to_int(role.get("can_create_dashboard", False)),
            "can_manage_metrics": bool_to_int(role.get("can_manage_metrics", False)),
            "can_approve_requests": bool_to_int(role.get("can_approve_requests", False)),
            "can_generate_reports": bool_to_int(role.get("can_generate_reports", False)),
            "can_manage_connectors": bool_to_int(role.get("can_manage_connectors", False)),
            "can_manage_security": bool_to_int(role.get("can_manage_security", False)),
            "status": role.get("status", "active"),
            "created_at": now,
            "updated_at": now,
        },
    )

    return role_id


def insert_user(db: Session, user: dict[str, Any]) -> str:
    user_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    db.execute(
        text(
            f"""
            INSERT INTO {USERS_TABLE} (
                id,
                full_name,
                email,
                role_name,
                status,
                created_at,
                updated_at
            )
            VALUES (
                :id,
                :full_name,
                :email,
                :role_name,
                :status,
                :created_at,
                :updated_at
            )
            """
        ),
        {
            "id": user_id,
            "full_name": user["full_name"],
            "email": user["email"],
            "role_name": user.get("role_name", "Viewer"),
            "status": user.get("status", "active"),
            "created_at": now,
            "updated_at": now,
        },
    )

    return user_id


def sample_roles() -> list[dict[str, Any]]:
    return [
        {
            "role_name": "Admin",
            "description": "Full access to all analytics platform features.",
            "can_upload_data": True,
            "can_ask_data": True,
            "can_create_dashboard": True,
            "can_manage_metrics": True,
            "can_approve_requests": True,
            "can_generate_reports": True,
            "can_manage_connectors": True,
            "can_manage_security": True,
            "status": "active",
        },
        {
            "role_name": "Analyst",
            "description": "Can upload data, ask questions, create dashboards and reports.",
            "can_upload_data": True,
            "can_ask_data": True,
            "can_create_dashboard": True,
            "can_manage_metrics": True,
            "can_approve_requests": False,
            "can_generate_reports": True,
            "can_manage_connectors": False,
            "can_manage_security": False,
            "status": "active",
        },
        {
            "role_name": "Viewer",
            "description": "Can view dashboards and ask basic data questions.",
            "can_upload_data": False,
            "can_ask_data": True,
            "can_create_dashboard": False,
            "can_manage_metrics": False,
            "can_approve_requests": False,
            "can_generate_reports": False,
            "can_manage_connectors": False,
            "can_manage_security": False,
            "status": "active",
        },
        {
            "role_name": "Approver",
            "description": "Can review and approve analytics requests.",
            "can_upload_data": False,
            "can_ask_data": True,
            "can_create_dashboard": False,
            "can_manage_metrics": False,
            "can_approve_requests": True,
            "can_generate_reports": True,
            "can_manage_connectors": False,
            "can_manage_security": False,
            "status": "active",
        },
    ]


@router.get("/roles")
def list_roles(db: Session = Depends(get_db)) -> dict[str, Any]:
    ensure_security_tables(db)

    rows = db.execute(
        text(
            f"""
            SELECT
                id,
                role_name,
                description,
                can_upload_data,
                can_ask_data,
                can_create_dashboard,
                can_manage_metrics,
                can_approve_requests,
                can_generate_reports,
                can_manage_connectors,
                can_manage_security,
                status,
                created_at,
                updated_at
            FROM {ROLES_TABLE}
            ORDER BY created_at DESC
            """
        )
    ).mappings().all()

    roles = [row_to_role(row) for row in rows]

    return {
        "total": len(roles),
        "roles": roles,
    }


@router.post("/roles")
def create_role(
    request: CreateRoleRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_security_tables(db)

    role_name = request.role_name.strip()

    if not role_name:
        raise HTTPException(status_code=400, detail="Role name is required.")

    if role_exists(db, role_name):
        raise HTTPException(status_code=400, detail="Role already exists.")

    role_id = insert_role(db, request.model_dump())
    db.commit()

    return {
        "message": "Role created successfully.",
        "role": {
            "id": role_id,
            "role_name": role_name,
            "status": request.status,
        },
    }


@router.post("/seed-roles")
def seed_roles(db: Session = Depends(get_db)) -> dict[str, Any]:
    ensure_security_tables(db)

    created_count = 0
    skipped_count = 0

    for role in sample_roles():
        if role_exists(db, role["role_name"]):
            skipped_count += 1
        else:
            insert_role(db, role)
            created_count += 1

    db.commit()

    return {
        "message": "Sample roles processed successfully.",
        "created": created_count,
        "skipped_existing": skipped_count,
    }


@router.get("/users")
def list_users(db: Session = Depends(get_db)) -> dict[str, Any]:
    ensure_security_tables(db)

    rows = db.execute(
        text(
            f"""
            SELECT
                id,
                full_name,
                email,
                role_name,
                status,
                created_at,
                updated_at
            FROM {USERS_TABLE}
            ORDER BY created_at DESC
            """
        )
    ).mappings().all()

    users = [dict(row) for row in rows]

    return {
        "total": len(users),
        "users": users,
    }


@router.post("/users")
def create_user(
    request: CreateUserRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_security_tables(db)

    full_name = request.full_name.strip()
    email = request.email.strip()

    if not full_name:
        raise HTTPException(status_code=400, detail="Full name is required.")

    if not email:
        raise HTTPException(status_code=400, detail="Email is required.")

    if user_exists(db, email):
        raise HTTPException(status_code=400, detail="User already exists.")

    if not role_exists(db, request.role_name):
        raise HTTPException(
            status_code=400,
            detail="Selected role does not exist. Create sample roles first.",
        )

    user_id = insert_user(db, request.model_dump())
    db.commit()

    return {
        "message": "User created successfully.",
        "user": {
            "id": user_id,
            "full_name": full_name,
            "email": email,
            "role_name": request.role_name,
        },
    }


@router.post("/sample-user")
def create_sample_user(db: Session = Depends(get_db)) -> dict[str, Any]:
    ensure_security_tables(db)

    for role in sample_roles():
        if not role_exists(db, role["role_name"]):
            insert_role(db, role)

    sample_email = "analyst@example.com"

    if user_exists(db, sample_email):
        db.commit()

        return {
            "message": "Sample user already exists.",
            "created": False,
        }

    user_id = insert_user(
        db,
        {
            "full_name": "Demo Analyst",
            "email": sample_email,
            "role_name": "Analyst",
            "status": "active",
        },
    )

    db.commit()

    return {
        "message": "Sample user created successfully.",
        "created": True,
        "user": {
            "id": user_id,
            "full_name": "Demo Analyst",
            "email": sample_email,
            "role_name": "Analyst",
        },
    }


@router.delete("/users/{user_id}")
def delete_user(
    user_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_security_tables(db)

    result = db.execute(
        text(
            f"""
            DELETE FROM {USERS_TABLE}
            WHERE id = :user_id
            """
        ),
        {"user_id": user_id},
    )

    db.commit()

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="User not found.")

    return {"message": "User deleted successfully."}


@router.delete("/roles/{role_id}")
def delete_role(
    role_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ensure_security_tables(db)

    result = db.execute(
        text(
            f"""
            DELETE FROM {ROLES_TABLE}
            WHERE id = :role_id
            """
        ),
        {"role_id": role_id},
    )

    db.commit()

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Role not found.")

    return {"message": "Role deleted successfully."}