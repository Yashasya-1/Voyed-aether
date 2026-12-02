# Build from the repository root:  docker build -f services/api/Dockerfile -t voyed-aether-api .
FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv
RUN useradd --create-home --uid 10001 aether
COPY engines /srv/engines
COPY services/api/requirements.txt /srv/api/requirements.txt
RUN pip install -r /srv/api/requirements.txt && pip install /srv/engines
COPY services/api/app /srv/api/app
WORKDIR /srv/api
USER aether
EXPOSE 8000
# $PORT is provided by most PaaS hosts (Render, Koyeb, Fly); default 8000 locally.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
