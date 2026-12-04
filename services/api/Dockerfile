# Build from the repository root:  docker build -f services/api/Dockerfile -t voyed-aether-api .
FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv
# rasterio >= 1.5 wheels link against the system libexpat.so.1, which the slim image does not ship
# ("libexpat.so.1: cannot open shared object file"). Install only that runtime library.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libexpat1 \
 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 10001 aether
COPY engines /srv/engines
COPY services/api/requirements.txt /srv/api/requirements.txt
RUN pip install -r /srv/api/requirements.txt && pip install /srv/engines
COPY services/api/app /srv/api/app
WORKDIR /srv/api
# fail the build (not the deploy) if a native dependency is missing
RUN python -c "import rasterio, pyproj, shapely; from rasterio.vrt import WarpedVRT; print('native libs ok', rasterio.__gdal_version__)"
USER aether
EXPOSE 8000
# $PORT is provided by most PaaS hosts (Render, Koyeb, Fly); default 8000 locally.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
