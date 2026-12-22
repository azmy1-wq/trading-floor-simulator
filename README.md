# AI-Powered Trading Floor Simulator

ESPRIT FinTech project, 2026-2027. FastAPI, React, PostgreSQL.

**Current phase: D0, foundation.** The interface, the API and the database run together. Two screens read real data: *System status* and *Parameters*. Sign-in arrives in phase D1, so keep the application on your own computer for now.

## Start

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/), started.

1. Open a terminal in this folder.
2. Create your settings file: `cp .env.example .env` (PowerShell accepts this command too).
3. Start everything: `docker compose up --build`. The first start downloads the images and takes a few minutes.
4. Open <http://localhost:5173>.

The API documentation is at <http://localhost:8000/api/docs>. Stop with `Ctrl+C`. Your data stays in place; `docker compose down -v` erases it.

## Check

With the application running, in a second terminal:

| Check | Command |
|---|---|
| Backend tests | `docker compose exec backend pytest` |
| Backend code quality | `docker compose exec backend sh -c "ruff check . && ruff format --check . && mypy"` |
| Frontend tests | `docker compose exec frontend npm test` |
| Frontend code quality and build | `docker compose exec frontend sh -c "npm run lint && npm run build"` |

Backend tests use a separate database, `trading_test`, recreated at each run.

## Organisation

```
backend/
  app/core/          settings, database, errors: shared by all modules
  app/modules/       one folder per business module
    registry.py      list of active modules
    models.py        list of tables, read by Alembic
    system/          health of the platform
    parameters/      simulation settings
  alembic/versions/  database changes, in order
  tests/             one folder per module
frontend/src/
  lib/api.ts         the only place that calls the API
  layout/            page frame and menu
  features/          one folder per module
  routes.tsx         screens
  navigation.ts      menu entries
```

A module contains `models.py` (tables), `schemas.py` (API input and output), `service.py` (business rules) and `router.py` (addresses). Rules stay in `service.py`, so that the API, the worker and the trading agent share them.

## Add a module

1. Create `backend/app/modules/<name>/` with the four files.
2. Add its router to `registry.py` and its tables to `models.py`.
3. Create the migration: `docker compose exec backend alembic revision --autogenerate --rev-id 0002 -m "add name"`. Read the file, then apply it with `docker compose exec backend alembic upgrade head`.
4. Create `frontend/src/features/<name>/`, then add it to `routes.tsx` and `navigation.ts`.
5. Write its tests.

Amounts and rates use `Decimal` in Python and `NUMERIC` or text in the database, never floating point.
