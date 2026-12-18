FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl XLA_FLAGS=--xla_force_host_platform_device_count=1 JAX_PLATFORMS=cpu RAY_USAGE_STATS_ENABLED=0
RUN apt-get update && apt-get install -y --no-install-recommends g++ libexpat1 curl ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
ARG XR_FRESH_COMMIT=b260853d46981ceb2ceb1562cb2117cbcd33dd49
ARG XR_FRESH_SHA256=50ff0b733fcf45297f3869b40ef33caf91ba96b64629dca71b3a392f57364fe9
RUN curl -fsSL -o /tmp/xr.tgz https://codeload.github.com/mmann1123/xr_fresh/tar.gz/${XR_FRESH_COMMIT} \
 && echo "${XR_FRESH_SHA256}  /tmp/xr.tgz" | sha256sum -c - \
 && tar xzf /tmp/xr.tgz -C /opt && mv /opt/xr_fresh-${XR_FRESH_COMMIT} /opt/xr_fresh && rm /tmp/xr.tgz \
 && rm -rf /opt/xr_fresh/docs /opt/xr_fresh/examples /opt/xr_fresh/.github \
 && cd /opt/xr_fresh && pip install --no-cache-dir --no-deps --no-build-isolation . \
 && cd / && python -c "import xr_fresh.rle, xr_fresh.dimension_reduction, xr_fresh.interpolate_series, xr_fresh.extractors_series"
COPY study.py ./
