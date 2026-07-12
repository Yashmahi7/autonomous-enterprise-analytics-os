from sqlalchemy import inspect

from backend.database.base import Base
from backend.database.session import engine

import backend.models  # noqa: F401


def initialize_database() -> None:
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    tables = inspector.get_table_names()

    print("Metadata database initialized successfully.")
    print("Tables created:")

    for table in tables:
        print(f"  - {table}")


if __name__ == "__main__":
    initialize_database()