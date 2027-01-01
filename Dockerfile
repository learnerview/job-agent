FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN pip install --no-cache-dir --no-compile -r requirements.txt && useradd --create-home appuser
COPY jobagent ./jobagent
RUN mkdir -p /app/artifacts/packets /app/profile && chown -R appuser:appuser /app
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=3)"
CMD ["uvicorn", "jobagent.api:app", "--host", "0.0.0.0", "--port", "8000"]
