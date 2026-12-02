# Build from the repository root: docker build -f services/scientific-engine/Dockerfile -t voyed-aether-worker .
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv
RUN useradd --create-home --uid 10001 aether
COPY engines /srv/engines
COPY services/scientific-engine/requirements.txt /srv/worker/requirements.txt
RUN pip install -r /srv/worker/requirements.txt && pip install /srv/engines
COPY services/scientific-engine/worker.py /srv/worker/worker.py
USER aether
CMD ["python", "/srv/worker/worker.py"]
