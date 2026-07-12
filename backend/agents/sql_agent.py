import os
import re

from dotenv import load_dotenv
from google import genai

load_dotenv()


def clean_sql_response(text: str) -> str:
    text = text.strip()
    text = re.sub(r"```sql", "", text, flags=re.IGNORECASE)
    text = text.replace("```", "")
    text = text.strip()

    if text.endswith(";"):
        text = text[:-1]

    return text.strip()


def generate_sql_with_gemini(
    question: str,
    schema_description: str,
) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    if not api_key or api_key == "your_actual_gemini_api_key":
        raise RuntimeError(
            "GEMINI_API_KEY is missing. Add your real Gemini API key in .env."
        )

    client = genai.Client(api_key=api_key)

    prompt = f"""
You are an expert DuckDB SQL generator for an enterprise analytics system.

You must generate SQL for an uploaded dataframe registered as this table:

uploaded_data

STRICT RULES:
1. Use only table name: uploaded_data
2. Generate only SELECT queries.
3. Never use INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, MERGE.
4. Always use double quotes around column names.
5. Return only SQL. No explanation. No markdown.
6. If the user asks for first rows, sample rows, show rows, preview, or details, use:
   SELECT * FROM uploaded_data LIMIT 10
7. Do not CAST columns when showing sample rows.
8. For totals, averages, ranking, top values, or numeric aggregations, use TRY_CAST.
9. Never use CAST for numeric conversion. Always use TRY_CAST.
10. If numeric values may contain commas, percentages, currency symbols, blanks, or hyphens, clean them first.
11. For numeric cleaning, prefer this pattern:
   TRY_CAST(REPLACE(REPLACE(REPLACE(REPLACE("Column", ',', ''), '%', ''), '₹', ''), '-', NULL) AS DOUBLE)
12. Use LIMIT 100 for detailed row outputs.
13. Use clear aliases.
14. If Correction Memory is provided, follow it carefully.

Schema and Correction Memory:
{schema_description}

Business question:
{question}
"""

    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
    )

    return clean_sql_response(response.text)