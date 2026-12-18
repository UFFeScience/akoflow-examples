FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
ARG SENTINEL_COMMIT=300214cb322673c04ac72bceeec88882f8dc7c0c
ARG SENTINEL_SHA256=34deb5df161bfb5d22586640723fe85ad3c9818f4a604a654853468ea55bbe4b
RUN curl -fsSL -o /tmp/s.tgz https://codeload.github.com/bancolombia/sentinel/tar.gz/${SENTINEL_COMMIT} \
 && echo "${SENTINEL_SHA256}  /tmp/s.tgz" | sha256sum -c - \
 && tar xzf /tmp/s.tgz -C /opt && mv /opt/sentinel-${SENTINEL_COMMIT} /opt/sentinel && rm /tmp/s.tgz \
 && rm -rf /opt/sentinel/docs /opt/sentinel/notebooks /opt/sentinel/paper/*.pdf \
 && cd /opt/sentinel && SETUPTOOLS_SCM_PRETEND_VERSION=1.0.2 pip install --no-cache-dir --no-deps . \
 && cd / && python -c "import sentinel.explorer, sentinel.detectors, sentinel.transformer, sentinel.simulation"
COPY study.py ./
