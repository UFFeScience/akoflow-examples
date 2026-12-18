FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
ARG CALZONE_COMMIT=861d48e7192c536c0ec14b724ae4a45135016025
ARG CALZONE_SHA256=7ed3d5d94b3f0d3d9dd04b81f534673d1b51cef9eab9832907719f62ffb2585b
RUN curl -fsSL -o /tmp/cz.tgz https://codeload.github.com/DIDSR/calzone/tar.gz/${CALZONE_COMMIT} \
 && echo "${CALZONE_SHA256}  /tmp/cz.tgz" | sha256sum -c - \
 && tar xzf /tmp/cz.tgz -C /opt && mv /opt/calzone-${CALZONE_COMMIT} /opt/calzone && rm /tmp/cz.tgz \
 && rm -rf /opt/calzone/docs /opt/calzone/paper /opt/calzone/gui \
 && cd /opt/calzone && pip install --no-cache-dir --no-deps --no-build-isolation . \
 && cd / && python -c "import calzone.metrics, calzone.utils, calzone.vis"
COPY study.py ./
