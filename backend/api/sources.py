import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.data_source import DataSource
from backend.models.dataset import Dataset
from backend.models.dataset_column import DatasetColumn
from backend.models.organization import Organization


router = APIRouter(
    prefix="/sources",
    tags=["Data Sources"],
)

UPLOAD_DIR = Path("storage/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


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


def read_uploaded_file(file_path: Path) -> pd.DataFrame:
    suffix = file_path.suffix.lower()

    if suffix == ".csv":
        return pd.read_csv(file_path)

    if suffix in [".xlsx", ".xls"]:
        return pd.read_excel(file_path)

    raise HTTPException(
        status_code=400,
        detail="Only CSV and Excel files are supported right now.",
    )


@router.post("/upload-file")
async def upload_file_source(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    original_filename = Path(file.filename).name
    suffix = Path(original_filename).suffix.lower()

    if suffix not in [".csv", ".xlsx", ".xls"]:
        raise HTTPException(
            status_code=400,
            detail="Only CSV and Excel files are supported.",
        )

    file_id = str(uuid.uuid4())
    saved_filename = f"{file_id}_{original_filename}"
    saved_path = UPLOAD_DIR / saved_filename

    file_bytes = await file.read()

    with saved_path.open("wb") as output_file:
        output_file.write(file_bytes)

    df = read_uploaded_file(saved_path)

    organization = get_or_create_demo_organization(db)

    source_name = f"{Path(original_filename).stem}_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"

    data_source = DataSource(
        organization_id=organization.id,
        name=source_name,
        source_type="file",
        encrypted_connection_config=json.dumps(
            {
                "file_path": str(saved_path),
                "original_filename": original_filename,
            }
        ),
        status="active",
        created_by=None,
    )

    db.add(data_source)
    db.commit()
    db.refresh(data_source)

    dataset = Dataset(
        organization_id=organization.id,
        data_source_id=data_source.id,
        name=Path(original_filename).stem,
        physical_name=original_filename,
        schema_name=None,
        description="Uploaded file dataset",
        row_count=len(df),
        status="active",
    )

    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    for column_name in df.columns:
        series = df[column_name]

        sample_values = (
            series.dropna()
            .astype(str)
            .head(5)
            .tolist()
        )

        dataset_column = DatasetColumn(
            organization_id=organization.id,
            dataset_id=dataset.id,
            name=str(column_name),
            data_type=str(series.dtype),
            is_nullable=bool(series.isna().any()),
            is_primary_key=False,
            is_foreign_key=False,
            null_percentage=float(series.isna().mean() * 100),
            unique_count=int(series.nunique(dropna=True)),
            sample_values=json.dumps(sample_values),
            description=None,
        )

        db.add(dataset_column)

    db.commit()

    return {
        "message": "File uploaded and metadata saved successfully.",
        "data_source_id": data_source.id,
        "dataset_id": dataset.id,
        "filename": original_filename,
        "rows": len(df),
        "columns": len(df.columns),
        "column_names": list(df.columns),
    }


@router.get("")
def list_data_sources(db: Session = Depends(get_db)) -> dict:
    data_sources = db.query(DataSource).order_by(DataSource.created_at.desc()).all()

    return {
        "total": len(data_sources),
        "data_sources": [
            {
                "id": source.id,
                "name": source.name,
                "source_type": source.source_type,
                "status": source.status,
                "created_at": source.created_at.isoformat(),
            }
            for source in data_sources
        ],
    }