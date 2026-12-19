"""Writes the API schema used to generate the frontend's TypeScript types.

Run from anywhere, with the backend's virtual environment:
    python scripts/export-openapi.py && npm --prefix frontend run gen:api
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
# Importing the app needs settings, but nothing here connects or signs anything.
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg2://unused")
os.environ.setdefault("JWT_SECRET", "unused-while-exporting-the-api-schema")

from app.main import app  # noqa: E402

target = ROOT / "frontend" / "openapi.json"
target.write_text(json.dumps(app.openapi(), indent=2) + "\n", encoding="utf-8", newline="\n")
print(f"Wrote {target}")
