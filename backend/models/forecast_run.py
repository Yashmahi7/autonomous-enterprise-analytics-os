import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.base import Base


class ForecastRun(Base):
    __tablename__ = "forecast_runs"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    metric_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("metrics.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    query_run_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("query_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    forecast_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    model_name: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    time_column: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    value_column: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    forecast_horizon: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=12,
    )

    frequency: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    validation_mae: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    validation_rmse: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    validation_mape: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    forecast_result: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON,
        nullable=True,
    )

    notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="completed",
    )

    created_by: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )