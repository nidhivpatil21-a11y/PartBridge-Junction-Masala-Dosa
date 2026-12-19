FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PARTBRIDGE_DB=/data/partbridge.db
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY frontend frontend
RUN mkdir -p /data
WORKDIR /app/backend
# Hosts such as Render/Railway/Fly provide $PORT.
CMD ["sh", "-c", "python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
