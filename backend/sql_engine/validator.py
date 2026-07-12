from dataclasses import dataclass

import sqlglot
from sqlglot import exp


@dataclass
class SQLValidationResult:
    valid: bool
    errors: list[str]


FORBIDDEN_TYPES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Create,
    exp.Alter,
    exp.Merge,
)


def validate_sql(sql: str) -> SQLValidationResult:
    errors: list[str] = []

    try:
        statements = sqlglot.parse(sql, read="duckdb")
    except Exception as error:
        return SQLValidationResult(
            valid=False,
            errors=[f"SQL parsing failed: {error}"],
        )

    if len(statements) != 1:
        errors.append("Only one SQL statement is allowed.")
        return SQLValidationResult(False, errors)

    tree = statements[0]

    for forbidden_type in FORBIDDEN_TYPES:
        if tree.find(forbidden_type):
            errors.append(f"Forbidden SQL operation: {forbidden_type.__name__}")

    tables = {
        table.name
        for table in tree.find_all(exp.Table)
        if table.name
    }

    allowed_tables = {"uploaded_data"}

    unauthorized_tables = tables - allowed_tables

    if unauthorized_tables:
        errors.append(
            "Unauthorized table used: "
            + ", ".join(sorted(unauthorized_tables))
        )

    if not isinstance(tree, exp.Select):
        errors.append("Only SELECT queries are allowed.")

    return SQLValidationResult(
        valid=len(errors) == 0,
        errors=errors,
    )