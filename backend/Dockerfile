FROM python:3.13-slim

RUN pip install --no-cache-dir uv

# Models are small: several threads would mostly wait for each other.
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1

# The environment lives outside /app so that the source folder mounted by
# Docker Compose does not hide it.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv PATH="/opt/venv/bin:$PATH" PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen
COPY . .

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"]
