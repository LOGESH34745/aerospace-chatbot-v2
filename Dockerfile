FROM python:3.12-slim

WORKDIR /app

# Copy and install dependencies first (layer caching)
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source
COPY backend/ ./backend/

# Copy frontend to serve as static files
COPY frontend/ ./frontend/

# Set working directory to app root so backend package imports work
WORKDIR /app
ENV PYTHONPATH=/app

EXPOSE 8000

CMD ["uvicorn", "backend.app:app", "--host", "0.0.0.0", "--port", "8000"]
