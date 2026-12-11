FROM rust@sha256:64232e656c058f4468e8d024e990acff04f0fd5a5c0a88a574dc37773d7325c9 AS builder
RUN apt-get update && apt-get install -y --no-install-recommends cmake g++ make libsqlite3-dev libzstd-dev pkg-config && rm -rf /var/lib/apt/lists/*
RUN cargo install grepq --version 1.7.1 --locked --root /opt/grepq

FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN apt-get update && apt-get install -y --no-install-recommends libsqlite3-0 libzstd1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir numpy==1.24.4 matplotlib==3.7.5
COPY --from=builder /opt/grepq/bin/grepq /usr/local/bin/grepq
WORKDIR /app
COPY study.py ./
