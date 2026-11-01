FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY frontend frontend
WORKDIR /app/backend
RUN useradd -m app && mkdir /data && chown -R app /data /app
USER app
ENV PORT=8000 MOTOMATCH_DB=/data/motomatch.db MOTOMATCH_ENV=production TRUST_PROXY=1
EXPOSE 8000
HEALTHCHECK --interval=30s CMD python -c "import urllib.request as u;u.urlopen('http://127.0.0.1:8000/api/health')" || exit 1
# One worker + threads: the login rate limiter lives in memory. For several workers, move it to Redis.
CMD ["gunicorn", "wsgi:app", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "8", "--timeout", "60"]
