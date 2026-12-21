FROM python:3.12-alpine@sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY service/requirements.txt /app/requirements.txt
RUN apk upgrade --no-cache && \
    python -m pip install --no-cache-dir --only-binary=:all: --upgrade pip==26.3.1 && \
    python -m pip install --no-cache-dir --only-binary=:all: -r requirements.txt && \
    python -m pip uninstall -y pip
COPY scripts/score_fcw_sample.py scripts/score_fcw_sample.py
COPY service/ service/
USER 65534:65534
CMD ["python", "-m", "uvicorn", "service.app:app", "--host", "127.0.0.1", "--port", "8080", "--no-proxy-headers", "--no-access-log"]
