# EdgeCrop V2

**Detect Early. Predict Smarter. Grow Better.**

This is the clean V2 workspace. The earlier V2 contents are preserved separately in
`C:\Users\Manas\EdgeCrop-V2-backup`; the original `C:\Users\Manas\EdgeCrop` was not changed.

## Project layout

- `backend/` — FastAPI, SQLAlchemy and Alembic
- `frontend/` — React, Vite, Tailwind CSS and browser-side libraries
- `ml/` — isolated model, inference and training work
- `iot/` — ESP32 firmware and integration documentation
- `docs/` — project and API documentation

## Local development setup

Prerequisites: Python 3.11+, Node.js 20.19+, npm, and Docker Compose.

1. Copy `.env.example` to `.env` and set a local-only PostgreSQL password.
2. Copy `backend\.env.example` to `backend\.env`. Set its `DB_*` values to
   match the corresponding PostgreSQL settings in `.env`; keep credentials in
   these ignored local files, not in source control.
3. Start the local database with `docker compose up -d postgres`.
4. Create and activate the backend environment:

   ```powershell
   py -3 -m venv backend\.venv
   .\backend\.venv\Scripts\Activate.ps1
   python -m pip install -r backend\requirements.txt
   ```

5. Install the frontend dependencies when beginning frontend work:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

## Backend and database

The backend uses environment-based Pydantic settings and SQLAlchemy sessions.
Alembic owns schema changes; application startup does not create tables.
From the repository root, run migrations, tests, and the API from the backend
directory:

```powershell
Set-Location backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The API health endpoint at `http://localhost:8000/health` verifies database
connectivity. The frontend remains a starter and is not part of this backend
stage.
