FROM python:3.12.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

RUN useradd --create-home --uid 10001 appuser

WORKDIR /app

COPY --chown=appuser:appuser pyproject.toml uv.lock alembic.ini ./
COPY --chown=appuser:appuser app ./app
COPY --chown=appuser:appuser migrations ./migrations

RUN pip install --no-cache-dir uv==0.13.10 \
    && uv sync --frozen --no-dev --no-editable \
    && mkdir -p /app/var/evidence \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=30s --retries=3 CMD python -c "import os, urllib.request; host = os.environ['TRUSTED_HOSTS'].split(',')[0].strip(); urls = ('http://127.0.0.1:8000/api/v1/health', 'http://127.0.0.1:8000/api/v1/ready'); [urllib.request.urlopen(urllib.request.Request(url, headers={'Host': host}), timeout=2).read() for url in urls]" || exit 1

CMD ["uv", "run", "--no-sync", "--no-dev", "python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
