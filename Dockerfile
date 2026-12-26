FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --upgrade pip && pip install -r backend/requirements.txt

COPY backend ./backend
COPY data ./data

RUN mkdir -p /app/data

EXPOSE 8000

CMD ["sh", "-c", "python -m backend.seed && uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
