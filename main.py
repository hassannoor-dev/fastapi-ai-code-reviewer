import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from google import genai
from google.genai import types
from google.genai.errors import APIError
from pydantic import BaseModel, Field

load_dotenv()

MODEL_ID = "gemini-3.5-flash-lite"
DB_PATH = Path("reviews.db")

app = FastAPI(title="AI Code Review API", version="1.0.0")


# --- Pydantic Schemas ---
class CodeIssue(BaseModel):
    line_hint: str = Field(description="Function name or approximate line/section")
    severity: str = Field(description="Must be 'low', 'medium', or 'high'")
    problem: str = Field(description="Concise explanation of the bug or flaw")
    fix: str = Field(description="Actionable fix")


class CodeReview(BaseModel):
    file_name: str
    quality_score: int = Field(description="Score from 1 to 10")
    summary: str = Field(description="One-sentence overall assessment")
    issues: list[CodeIssue]


class ReviewRequest(BaseModel):
    file_name: str = Field(min_length=1, examples=["chat.py"])
    code: str = Field(min_length=1, description="Source code to review")


class StoredReview(CodeReview):
    id: int
    created_at: str


# --- Database Setup ---
def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_name TEXT NOT NULL,
                quality_score INTEGER NOT NULL,
                summary TEXT NOT NULL,
                issues_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )


init_db()


# --- API Endpoints ---
@app.get("/")
def health_check() -> dict[str, str]:
    return {"status": "ok", "model": MODEL_ID}


@app.post("/review", response_model=StoredReview)
def create_review(payload: ReviewRequest) -> StoredReview:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY is not configured.")

    prompt = f"Review this file ({payload.file_name}):\n\n```\n{payload.code}\n```"
    client = genai.Client(api_key=api_key)
    try:
        response = client.models.generate_content(
            model=MODEL_ID,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction="You are a senior Python engineer doing a strict, practical code review.",
                temperature=0.2,
                response_mime_type="application/json",
                response_schema=CodeReview,
            ),
        )
    except APIError as e:
        raise HTTPException(status_code=502, detail=f"Gemini API error: {e.message}")
    finally:
        client.close()

    if not isinstance(response.parsed, CodeReview):
        raise HTTPException(status_code=502, detail="Model returned invalid structured output.")

    review = response.parsed
    created_at = datetime.now(timezone.utc).isoformat()
    issues_json = json.dumps([issue.model_dump() for issue in review.issues])

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(
            """
            INSERT INTO reviews (file_name, quality_score, summary, issues_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (review.file_name, review.quality_score, review.summary, issues_json, created_at),
        )
        review_id = cursor.lastrowid or 0

    return StoredReview(
        id=review_id,
        created_at=created_at,
        **review.model_dump(),
    )


@app.get("/reviews", response_model=list[StoredReview])
def list_reviews() -> list[StoredReview]:
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM reviews ORDER BY id DESC").fetchall()

    results: list[StoredReview] = []
    for row in rows:
        raw_issues = json.loads(row["issues_json"])
        results.append(
            StoredReview(
                id=row["id"],
                file_name=row["file_name"],
                quality_score=row["quality_score"],
                summary=row["summary"],
                issues=[CodeIssue(**item) for item in raw_issues],
                created_at=row["created_at"],
            )
        )
    return results


@app.delete("/reviews/{review_id}")
def delete_review(review_id: int) -> dict[str, str]:
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute("DELETE FROM reviews WHERE id = ?", (review_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Review with id {review_id} not found.")
    return {"status": "deleted", "id": str(review_id)}