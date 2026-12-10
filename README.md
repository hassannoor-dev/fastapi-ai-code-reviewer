# FastAPI AI Code Reviewer

A REST API built with FastAPI, SQLite, and the Google GenAI SDK (`google-genai`) that analyzes source code files, returns structured Pydantic-validated review reports, and persists review history in a local database.

## Overview

This service exposes an HTTP interface around an LLM-powered code review pipeline. Incoming code payloads are validated via Pydantic schemas, evaluated by Gemini (`gemini-3.5-flash-lite`) using strict JSON schema enforcement, stored in SQLite (`reviews.db`), and served with auto-generated OpenAPI/Swagger documentation.

## Tech Stack

- **Framework:** FastAPI (`fastapi[standard]`)
- **AI SDK:** Google GenAI SDK (`google-genai`)
- **Validation & Serialization:** Pydantic v2
- **Database:** SQLite (`sqlite3` with parameterized queries)

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Health check returning service status and active model ID |
| `POST` | `/review` | Validates `file_name` and `code`, runs structured AI review, and saves the result to SQLite |
| `GET` | `/reviews` | Retrieves all stored code reviews ordered from newest to oldest |
| `DELETE` | `/reviews/{review_id}` | Deletes a stored code review by ID and returns `404` if not found |

## Setup & Local Development

1. Clone the repository and navigate to the project directory:
   ```bash
   git clone [https://github.com/hassannoor-dev/fastapi-ai-code-reviewer.git](https://github.com/hassannoor-dev/fastapi-ai-code-reviewer.git)
   cd fastapi-ai-code-reviewer
   ```

2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Create a `.env` file in the root directory and add your Gemini API key:
   ```env
   GEMINI_API_KEY=your_api_key_here
   ```

5. Start the development server:
   ```bash
   fastapi dev main.py
   ```

6. Open the interactive Swagger UI at `http://127.0.0.1:8000/docs` to test endpoints directly in the browser.

## Example Request (`POST /review`)

```json
{
  "file_name": "math_utils.py",
  "code": "def divide(a, b):\n    return a / b"
}
```