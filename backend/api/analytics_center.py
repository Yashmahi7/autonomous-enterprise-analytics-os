import json
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.data_source import DataSource
from backend.models.dataset import Dataset


router = APIRouter(
    prefix="/analytics-center",
    tags=["Analytics Center"],
)


class AnomalyRequest(BaseModel):
    dataset_id: str
    numeric_column: str
    z_score_threshold: float = 2.5


def read_dataset_file(file_path: str) -> pd.DataFrame:
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".csv":
        encodings = ["utf-8", "latin1", "cp1252", "ISO-8859-1"]

        for encoding in encodings:
            try:
                return pd.read_csv(path, encoding=encoding)
            except UnicodeDecodeError:
                continue

        raise HTTPException(
            status_code=400,
            detail="Could not read CSV file due to encoding issue.",
        )

    if suffix in [".xlsx", ".xls"]:
        return pd.read_excel(path)

    raise HTTPException(
        status_code=400,
        detail="Unsupported file type.",
    )


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    cleaned_df = df.copy()

    for column in cleaned_df.columns:
        if cleaned_df[column].dtype == "object":
            cleaned_values = (
                cleaned_df[column]
                .astype(str)
                .str.strip()
                .str.replace(",", "", regex=False)
                .str.replace("%", "", regex=False)
                .str.replace("₹", "", regex=False)
                .str.replace("$", "", regex=False)
            )

            cleaned_values = cleaned_values.replace(
                {
                    "-": None,
                    "": None,
                    "nan": None,
                    "None": None,
                    "NA": None,
                    "N/A": None,
                }
            )

            numeric_values = pd.to_numeric(
                cleaned_values,
                errors="coerce",
            )

            numeric_count = numeric_values.notna().sum()
            total_count = cleaned_values.notna().sum()

            if total_count > 0 and numeric_count / total_count >= 0.6:
                cleaned_df[column] = numeric_values

    return cleaned_df


def get_dataset_dataframe(
    dataset_id: str,
    db: Session,
) -> tuple[Dataset, pd.DataFrame]:
    dataset = (
        db.query(Dataset)
        .filter(Dataset.id == dataset_id)
        .first()
    )

    if not dataset:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found.",
        )

    data_source = (
        db.query(DataSource)
        .filter(DataSource.id == dataset.data_source_id)
        .first()
    )

    if not data_source:
        raise HTTPException(
            status_code=404,
            detail="Data source not found.",
        )

    connection_config = json.loads(data_source.encrypted_connection_config)
    file_path = connection_config["file_path"]

    df = read_dataset_file(file_path)
    df = clean_dataframe(df)

    return dataset, df


def dataframe_preview(df: pd.DataFrame, limit: int = 20) -> list[dict[str, Any]]:
    preview = df.head(limit).copy()
    preview = preview.where(pd.notnull(preview), None)

    return json.loads(
        preview.to_json(
            orient="records",
            date_format="iso",
        )
    )


@router.get("/datasets")
def list_datasets(db: Session = Depends(get_db)) -> dict[str, Any]:
    datasets = db.query(Dataset).order_by(Dataset.created_at.desc()).all()

    return {
        "total": len(datasets),
        "datasets": [
            {
                "id": dataset.id,
                "name": dataset.name,
                "physical_name": dataset.physical_name,
                "row_count": dataset.row_count,
                "status": dataset.status,
            }
            for dataset in datasets
        ],
    }


@router.get("/summary/{dataset_id}")
def get_dataset_summary(
    dataset_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    dataset, df = get_dataset_dataframe(
        dataset_id=dataset_id,
        db=db,
    )

    numeric_columns = df.select_dtypes(include="number").columns.tolist()
    text_columns = [
        column
        for column in df.columns
        if column not in numeric_columns
    ]

    missing_values = {
        column: int(df[column].isna().sum())
        for column in df.columns
    }

    numeric_summary = []

    for column in numeric_columns:
        series = df[column].dropna()

        if series.empty:
            continue

        numeric_summary.append(
            {
                "column": column,
                "count": int(series.count()),
                "mean": float(series.mean()),
                "median": float(series.median()),
                "min": float(series.min()),
                "max": float(series.max()),
                "std": float(series.std()) if series.count() > 1 else 0.0,
            }
        )

    return {
        "dataset": {
            "id": dataset.id,
            "name": dataset.name,
            "physical_name": dataset.physical_name,
            "row_count": len(df),
            "column_count": len(df.columns),
        },
        "columns": list(df.columns),
        "numeric_columns": numeric_columns,
        "text_columns": text_columns,
        "missing_values": missing_values,
        "numeric_summary": numeric_summary,
        "preview": dataframe_preview(df),
    }


@router.post("/anomalies")
def detect_anomalies(
    request: AnomalyRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    dataset, df = get_dataset_dataframe(
        dataset_id=request.dataset_id,
        db=db,
    )

    if request.numeric_column not in df.columns:
        raise HTTPException(
            status_code=400,
            detail="Selected numeric column not found in dataset.",
        )

    values = pd.to_numeric(
        df[request.numeric_column],
        errors="coerce",
    )

    mean_value = values.mean()
    std_value = values.std()

    if pd.isna(std_value) or std_value == 0:
        return {
            "dataset": dataset.name,
            "numeric_column": request.numeric_column,
            "message": "Anomaly detection not possible because standard deviation is zero.",
            "total_rows": len(df),
            "anomaly_count": 0,
            "anomalies": [],
        }

    z_scores = (values - mean_value) / std_value

    result_df = df.copy()
    result_df["z_score"] = z_scores
    result_df["is_anomaly"] = z_scores.abs() >= request.z_score_threshold

    anomalies_df = result_df[result_df["is_anomaly"]].copy()

    anomalies_df = anomalies_df.sort_values(
        by="z_score",
        key=lambda series: series.abs(),
        ascending=False,
    )

    anomalies_preview = dataframe_preview(anomalies_df, limit=100)

    chart_data = result_df[[request.numeric_column, "z_score", "is_anomaly"]].copy()
    chart_data["row_number"] = range(1, len(chart_data) + 1)

    chart_data = chart_data.where(pd.notnull(chart_data), None)

    return {
        "dataset": dataset.name,
        "numeric_column": request.numeric_column,
        "threshold": request.z_score_threshold,
        "mean": float(mean_value),
        "std": float(std_value),
        "total_rows": len(df),
        "anomaly_count": len(anomalies_df),
        "anomalies": anomalies_preview,
        "chart_data": json.loads(
            chart_data.to_json(
                orient="records",
                date_format="iso",
            )
        ),
    }