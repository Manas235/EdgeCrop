# Backend

The API uses FastAPI, Pydantic Settings and SQLAlchemy. Database connection
values are read from `backend/.env`; passwords use `SecretStr` in settings and
are assembled into a SQLAlchemy URL without being logged.

## Setup

```powershell
if (-not (Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
# Match DB_* settings to the root PostgreSQL settings; do not commit backend\.env.
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
```

Run the API from this directory:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The database-backed health endpoint is `GET /health`. Apply schema changes
using Alembic from this directory:

```powershell
.\.venv\Scripts\alembic.exe upgrade head
```

Create future schema changes as Alembic revisions; do not use
`Base.metadata.create_all()` for application startup.

## Accounts and farms

Set `JWT_SECRET_KEY` in `backend/.env` to a private random value of at least
32 characters. `backend/.env.example` contains a placeholder, not a usable
signing key. Access tokens expire after the configured
`JWT_ACCESS_TOKEN_MINUTES`.

- `POST /auth/register` creates an account and returns a bearer token.
- `POST /auth/login` authenticates an account and returns a bearer token.
- `GET /auth/me` returns the authenticated account.
- `GET /farms` lists only farms owned by the authenticated account.
- `POST /farms` creates a farm for the authenticated account.
- `GET /farms/{farm_id}/zones` lists zones belonging to an owned farm.
- `POST /farms/{farm_id}/zones` creates a zone for an owned farm. `name` is
  required; `area_hectares` is optional and must be positive.
- `GET /farms/{farm_id}/crops` lists crop records in zones belonging to an
  owned farm.
- `POST /farms/{farm_id}/crops` creates a crop in that farm. The request must
  include a `zone_id` belonging to the farm; expected harvest cannot precede
  planting.
- `GET /crops/{crop_id}` returns a crop only to the owner of its farm.
- `GET /disease-detections/status` reports disease-model availability.
- `POST /disease-detections` validates an authenticated image upload. Until a
  model is configured, it returns `503 MODEL_NOT_CONFIGURED`; it does not
  store the image or produce a prediction.

Disease detection accepts JPEG, PNG, or WebP files up to 10 MiB. A valid upload
is discarded when no model is configured. No prediction or confidence value is
fabricated.

Send the token as `Authorization: Bearer <access_token>` for protected
endpoints. Farm ownership is derived from the token; clients cannot choose an
owner ID.
