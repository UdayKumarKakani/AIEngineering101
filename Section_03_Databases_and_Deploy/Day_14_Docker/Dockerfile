# 1. Start from an official, small Python image
FROM python:3.12-slim

# 2. Python settings for containers: no .pyc files, logs appear immediately
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 3. All following commands run in /app
WORKDIR /app

# 4. Dependencies first: this layer is cached until requirements.txt changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5. Then the code (changes often, so it comes last)
COPY main.py .

# 6. Don't run as root; give the app a folder for the SQLite file (mount a volume here)
RUN useradd --create-home appuser && mkdir /data && chown appuser /data
USER appuser
ENV DATABASE_URL=sqlite:////data/quotes.db \
    APP_ENV=docker

# 7. Document the port, tell Docker how to check the app is healthy, and start it
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
