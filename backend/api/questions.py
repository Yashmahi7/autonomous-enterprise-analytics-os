import json
import re
import time
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.agents.sql_agent import generate_sql_with_gemini
from backend.database.session import get_db
from backend.models.data_source import DataSource
from backend.models.dataset import Dataset
from backend.models.dataset_column import DatasetColumn
from backend.models.organization import Organization
from backend.models.question import Question
from backend.models.query_result import QueryResult
from backend.models.query_run import QueryRun
from backend.sql_engine.validator import validate_sql


router = APIRouter(
    prefix="/questions",
    tags=["Ask Data"],
)


class AskQuestionRequest(BaseModel):
    dataset_id: str
    question: str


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


def clean_dataframe_for_sql(df: pd.DataFrame) -> pd.DataFrame:
    cleaned_df = df.copy()
    cleaned_df.columns = [str(column).strip() for column in cleaned_df.columns]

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
        total_count = cleaned_df[column].notna().sum()

        if should_force_numeric and numeric_count > 0:
            cleaned_df[column] = numeric_values
            continue

        if total_count > 0 and numeric_count / total_count >= 0.3:
            cleaned_df[column] = numeric_values

    return cleaned_df


def dataframe_records(df: pd.DataFrame, limit: int = 100) -> list[dict[str, Any]]:
    preview = df.head(limit).copy()

    for column in preview.columns:
        if pd.api.types.is_datetime64_any_dtype(preview[column]):
            preview[column] = preview[column].astype(str)

    preview = preview.where(pd.notnull(preview), None)

    return json.loads(
        preview.to_json(
            orient="records",
            date_format="iso",
        )
    )


def simplify_total_votes_casts(sql: str) -> str:
    """
    Total Votes is already cleaned into a numeric column in pandas.
    So SQL must not use REPLACE("Total Votes", ...), because DuckDB REPLACE
    works only on text columns.
    """

    numeric_types = [
        "BIGINT",
        "DOUBLE",
        "INTEGER",
        "INT",
        "FLOAT",
        "REAL",
    ]

    for numeric_type in numeric_types:
        pattern = (
            r'TRY_CAST\s*\('
            r'.*?"Total Votes".*?'
            r'\s+AS\s+'
            rf'{numeric_type}'
            r'\s*\)'
        )

        sql = re.sub(
            pattern,
            f'TRY_CAST("Total Votes" AS {numeric_type})',
            sql,
            flags=re.IGNORECASE | re.DOTALL,
        )

    return sql


def make_sql_duckdb_safe(sql: str) -> str:
    """
    Make Gemini SQL safer for DuckDB.

    Fixes:
    1. CAST -> TRY_CAST
    2. Avoids REPLACE(DOUBLE, ',', '') errors
    3. Keeps Total Votes safe after pandas numeric cleaning
    """

    safe_sql = sql.strip()

    safe_sql = re.sub(
        r"(?<!TRY_)CAST\s*\(",
        "TRY_CAST(",
        safe_sql,
        flags=re.IGNORECASE,
    )

    safe_sql = simplify_total_votes_casts(safe_sql)

    safe_sql = safe_sql.replace(
        'REPLACE("Total Votes",',
        'REPLACE(TRY_CAST("Total Votes" AS VARCHAR),',
    )

    safe_sql = safe_sql.replace(
        'REPLACE("Votes",',
        'REPLACE(TRY_CAST("Votes" AS VARCHAR),',
    )

    safe_sql = safe_sql.replace(
        'TRY_CAST("Total Votes" AS VARCHAR) AS BIGINT',
        '"Total Votes" AS BIGINT',
    )

    safe_sql = safe_sql.replace(
        'TRY_CAST("Total Votes" AS VARCHAR) AS DOUBLE',
        '"Total Votes" AS DOUBLE',
    )

    return safe_sql


def get_correction_memory(db: Session, limit: int = 10) -> tuple[str, int]:
    try:
        rows = db.execute(
            text(
                """
                SELECT
                    question,
                    wrong_sql,
                    corrected_sql,
                    correction_type,
                    explanation
                FROM correction_center_items
                WHERE status = 'active'
                ORDER BY created_at DESC
                LIMIT :limit
                """
            ),
            {
                "limit": limit,
            },
        ).mappings().all()

    except Exception:
        return "", 0

    if not rows:
        return "", 0

    memory_lines = [
        "\nCorrection Memory:",
        "Use these previous user corrections when generating SQL:",
    ]

    for index, row in enumerate(rows, start=1):
        memory_lines.append(f"\nCorrection {index}:")
        memory_lines.append(f"Question: {row.get('question') or '-'}")
        memory_lines.append(f"Correction Type: {row.get('correction_type') or '-'}")
        memory_lines.append(f"Explanation: {row.get('explanation') or '-'}")

        if row.get("wrong_sql"):
            memory_lines.append(f"Wrong SQL: {row.get('wrong_sql')}")

        if row.get("corrected_sql"):
            memory_lines.append(f"Corrected SQL: {row.get('corrected_sql')}")

    return "\n".join(memory_lines), len(rows)


@router.get("/datasets")
def list_datasets(db: Session = Depends(get_db)) -> dict:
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


@router.post("/ask")
def ask_question(
    request: AskQuestionRequest,
    db: Session = Depends(get_db),
) -> dict:
    dataset = (
        db.query(Dataset)
        .filter(Dataset.id == request.dataset_id)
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

    columns = (
        db.query(DatasetColumn)
        .filter(DatasetColumn.dataset_id == dataset.id)
        .all()
    )

    schema_description = "\n".join(
        [
            f'- "{column.name}" ({column.data_type})'
            for column in columns
        ]
    )

    correction_memory, corrections_used_count = get_correction_memory(db)

    if correction_memory:
        schema_description = f"{schema_description}\n{correction_memory}"

    organization = (
        db.query(Organization)
        .filter(Organization.id == dataset.organization_id)
        .first()
    )

    question_record = Question(
        organization_id=dataset.organization_id,
        user_id=None,
        data_source_id=data_source.id,
        question_text=request.question,
        status="submitted",
    )

    db.add(question_record)
    db.commit()
    db.refresh(question_record)

    try:
        generated_sql = generate_sql_with_gemini(
            question=request.question,
            schema_description=schema_description,
        )

        generated_sql = make_sql_duckdb_safe(generated_sql)

        validation = validate_sql(generated_sql)

        query_run = QueryRun(
            organization_id=dataset.organization_id,
            question_id=question_record.id,
            user_id=None,
            generated_sql=generated_sql,
            validated_sql=generated_sql if validation.valid else None,
            status="validated" if validation.valid else "validation_failed",
        )

        db.add(query_run)
        db.commit()
        db.refresh(query_run)

        if not validation.valid:
            query_run.error_message = "; ".join(validation.errors)
            db.commit()

            raise HTTPException(
                status_code=400,
                detail={
                    "message": "Generated SQL failed validation.",
                    "generated_sql": generated_sql,
                    "errors": validation.errors,
                },
            )

        df = clean_dataframe_for_sql(read_dataset_file(file_path))

        start_time = time.perf_counter()

        connection = duckdb.connect(database=":memory:")
        connection.register("uploaded_data", df)

        result_df = connection.execute(generated_sql).df()

        connection.close()

        execution_time_ms = int((time.perf_counter() - start_time) * 1000)

        query_run.status = "completed"
        query_run.execution_time_ms = execution_time_ms
        query_run.row_count = len(result_df)

        result_preview = dataframe_records(result_df, limit=100)

        query_result = QueryResult(
            organization_id=dataset.organization_id,
            query_run_id=query_run.id,
            columns=[
                {
                    "name": str(column),
                    "type": str(result_df[column].dtype),
                }
                for column in result_df.columns
            ],
            result_preview=result_preview,
            row_count=len(result_df),
            is_truncated=len(result_df) > 100,
            storage_uri=None,
        )

        db.add(query_result)
        db.commit()

        return {
            "message": "Question answered successfully.",
            "organization": organization.name if organization else None,
            "dataset": dataset.name,
            "question": request.question,
            "generated_sql": generated_sql,
            "execution_time_ms": execution_time_ms,
            "row_count": len(result_df),
            "columns": list(result_df.columns),
            "result_preview": result_preview,
            "corrections_used_count": corrections_used_count,
        }

    except HTTPException:
        raise

    except Exception as error:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail=str(error),
        )