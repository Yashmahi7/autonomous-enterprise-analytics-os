import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.base import Base


class MetricDimension(Base):
    __tablename__ = "metric_dimensions"

    __table_args__ = (
        UniqueConstraint(
            "metric_id",
            "dimension_name",
            name="uq_metric_dimensions_metric_name",
        ),
    )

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

    metric_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("metrics.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    dataset_column_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("dataset_columns.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    dimension_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    display_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="active",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )