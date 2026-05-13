FROM python:3.8-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

COPY pyproject.toml .

RUN uv sync --no-dev

COPY agent.py .

EXPOSE 8000

CMD ["uv", "run", "uvicorn", "agent:app", "--host", "0.0.0.0", "--port", "8000"]