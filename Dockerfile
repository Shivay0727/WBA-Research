FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY service/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY scripts/score_fcw_sample.py scripts/score_fcw_sample.py
COPY service/ service/
USER 65534:65534
CMD ["python", "-m", "uvicorn", "service.app:app", "--host", "127.0.0.1", "--port", "8080", "--no-proxy-headers", "--no-access-log"]
