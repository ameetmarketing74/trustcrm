# Works on any container host. Build from the repo root: docker build -t one-crm .
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv/backend
COPY backend/ ./
# Editable, so the app finds ../admin next to it.
RUN pip install --no-cache-dir -e .
COPY admin/ /srv/admin/
COPY tracking-tag/src/ /srv/tracking-tag/src/
RUN useradd --system crm
USER crm
EXPOSE 8000
# Migrations are a separate, deliberate step: alembic upgrade head
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
