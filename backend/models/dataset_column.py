import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.base import Base


class DatasetColumn(Base):
    __tablename__ = "dataset_columns"

    __table_args__ = (
        UniqueConstraint(
            "dataset_id",
            "name",
            name="uq_dataset_columns_dataset_name",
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

    dataset_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    data_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    is_nullable: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    is_primary_key: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    is_foreign_key: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
    )

    null_percentage: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    unique_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    sample_values: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )