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
    prefix="/forecasting-center",
    tags=["Forecasting Center"],
)


class ForecastRequest(BaseModel):
    dataset_id: str
    numeric_column: str
    date_column: str | None = None
    periods: int = 10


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


def clean_column_names(df: pd.DataFrame) -> pd.DataFrame:
    cleaned_df = df.copy()
    cleaned_df.columns = [str(column).strip() for column in cleaned_df.columns]
    return cleaned_df


def clean_number_series(series: pd.Series) -> pd.Series:
    cleaned_values = (
        series.astype(str)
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

    return pd.to_numeric(
        cleaned_values,
        errors="coerce",
    )


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    cleaned_df = clean_column_names(df)

    text_column_keywords = [
        "candidate",
        "candidate name",
        "name",
        "party",
        "state",
        "constituency",
        "pc name",
        "category",
        "region",
        "market",
        "country",
        "symbol",
    ]

    numeric_priority_keywords = [
        "total votes",
        "votes",
        "vote",
        "pc no",
        "number",
        "count",
        "sales",
        "profit",
        "revenue",
        "amount",
        "price",
        "score",
        "quantity",
        "value",
    ]

    for column in cleaned_df.columns:
        column_lower = column.lower()

        should_force_numeric = any(
            keyword in column_lower
            for keyword in numeric_priority_keywords
        )

        should_keep_text = any(
            keyword in column_lower
            for keyword in text_column_keywords
        )

        if should_keep_text and not should_force_numeric:
            continue

        numeric_values = clean_number_series(cleaned_df[column])

        numeric_count = numeric_values.notna().sum()
        total_count = cleaned_df[column].notna().sum()

        if should_force_numeric and numeric_count > 0:
            cleaned_df[column] = numeric_values
            continue

        if total_count > 0 and numeric_count / total_count >= 0.3:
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


def detect_date_columns(df: pd.DataFrame) -> list[str]:
    date_columns = []

    for column in df.columns:
        column_lower = column.lower()

        looks_like_date = any(
            keyword in column_lower
            for keyword in ["date", "year", "month", "day", "time"]
        )

        if looks_like_date:
            converted = pd.to_datetime(
                df[column],
                errors="coerce",
            )

            if converted.notna().sum() >= max(2, len(df) * 0.5):
                date_columns.append(column)

    return date_columns


def sort_numeric_columns(numeric_columns: list[str]) -> list[str]:
    priority_keywords = [
        "total votes",
        "votes",
        "vote",
        "sales",
        "profit",
        "revenue",
        "amount",
        "score",
        "quantity",
        "value",
        "pc no",
    ]

    def priority_score(column: str) -> int:
        column_lower = column.lower()

        for index, keyword in enumerate(priority_keywords):
            if keyword in column_lower:
                return index

        return 999

    return sorted(
        numeric_columns,
        key=priority_score,
    )


def linear_forecast(
    values: list[float],
    periods: int,
) -> tuple[list[float], float, float]:
    n = len(values)

    if n < 2:
        raise HTTPException(
            status_code=400,
            detail="At least 2 numeric values are required for forecasting.",
        )

    x_values = list(range(1, n + 1))
    y_values = values

    x_mean = sum(x_values) / n
    y_mean = sum(y_values) / n

    numerator = sum(
        (x_values[i] - x_mean) * (y_values[i] - y_mean)
        for i in range(n)
    )

    denominator = sum(
        (x_values[i] - x_mean) ** 2
        for i in range(n)
    )

    if denominator == 0:
        slope = 0.0
    else:
        slope = numerator / denominator

    intercept = y_mean - slope * x_mean

    forecast_values = []

    for future_x in range(n + 1, n + periods + 1):
        prediction = intercept + slope * future_x
        forecast_values.append(float(prediction))

    return forecast_values, float(slope), float(intercept)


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


@router.get("/columns/{dataset_id}")
def get_forecast_columns(
    dataset_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    dataset, df = get_dataset_dataframe(
        dataset_id=dataset_id,
        db=db,
    )

    numeric_columns = df.select_dtypes(include="number").columns.tolist()
    numeric_columns = sort_numeric_columns(numeric_columns)

    date_columns = detect_date_columns(df)

    return {
        "dataset": dataset.name,
        "columns": list(df.columns),
        "numeric_columns": numeric_columns,
        "date_columns": date_columns,
    }


@router.post("/forecast")
def generate_forecast(
    request: ForecastRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    dataset, df = get_dataset_dataframe(
        dataset_id=request.dataset_id,
        db=db,
    )

    if request.numeric_column not in df.columns:
        raise HTTPException(
            status_code=400,
            detail="Numeric column not found.",
        )

    df[request.numeric_column] = clean_number_series(df[request.numeric_column])

    if request.periods < 1 or request.periods > 50:
        raise HTTPException(
            status_code=400,
            detail="Forecast periods must be between 1 and 50.",
        )

    working_df = df.copy()

    if request.date_column and request.date_column in working_df.columns:
        working_df[request.date_column] = pd.to_datetime(
            working_df[request.date_column],
            errors="coerce",
        )

        working_df = working_df.dropna(
            subset=[request.date_column, request.numeric_column]
        )

        if working_df.empty:
            raise HTTPException(
                status_code=400,
                detail="No valid rows found for selected date and numeric column.",
            )

        trend_df = (
            working_df
            .groupby(request.date_column)[request.numeric_column]
            .sum()
            .reset_index()
            .sort_values(by=request.date_column)
        )

        label_column = request.date_column

    else:
        working_df = working_df.dropna(subset=[request.numeric_column]).copy()

        if working_df.empty:
            raise HTTPException(
                status_code=400,
                detail="No valid numeric values found for forecasting.",
            )

        trend_df = pd.DataFrame(
            {
                "Period": range(1, len(working_df) + 1),
                request.numeric_column: working_df[request.numeric_column].values,
            }
        )

        label_column = "Period"

    trend_df = trend_df.tail(100).copy()

    actual_values = [
        float(value)
        for value in trend_df[request.numeric_column].dropna().tolist()
    ]

    forecast_values, slope, intercept = linear_forecast(
        values=actual_values,
        periods=request.periods,
    )

    actual_data = []

    for _, row in trend_df.iterrows():
        label_value = row[label_column]

        if hasattr(label_value, "isoformat"):
            label_value = label_value.isoformat()

        actual_data.append(
            {
                "period": str(label_value),
                "value": float(row[request.numeric_column]),
                "type": "actual",
            }
        )

    forecast_data = []

    for index, value in enumerate(forecast_values, start=1):
        forecast_data.append(
            {
                "period": f"Forecast {index}",
                "value": value,
                "type": "forecast",
            }
        )

    return {
        "message": "Forecast generated successfully.",
        "dataset": dataset.name,
        "numeric_column": request.numeric_column,
        "date_column": request.date_column,
        "periods": request.periods,
        "method": "Simple linear trend forecast",
        "slope": slope,
        "intercept": intercept,
        "actual_data": actual_data,
        "forecast_data": forecast_data,
        "combined_data": actual_data + forecast_data,
    }