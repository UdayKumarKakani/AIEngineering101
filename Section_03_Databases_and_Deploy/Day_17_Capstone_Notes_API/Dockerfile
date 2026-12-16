FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py ./
COPY routers/ routers/

RUN useradd --create-home appuser && mkdir /data && chown appuser /data
USER appuser

# SECRET_KEY must be set at run time: docker run -e SECRET_KEY=... (never bake it into the image)
ENV DATABASE_URL=sqlite:////data/notes.db \
    PORT=8000

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
    CMD python -c "import os, urllib.request as u; u.urlopen('http://localhost:' + os.environ['PORT'] + '/health')"
CMD uvicorn main:app --host 0.0.0.0 --port ${PORT}
