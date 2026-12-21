FROM python:3.12-slim
WORKDIR /app
COPY service/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY scripts/score_fcw_sample.py scripts/score_fcw_sample.py
COPY service/ service/
USER 65534:65534
CMD ["sh", "-c", "exec uvicorn service.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
