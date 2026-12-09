FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg
RUN apt-get update && apt-get install -y --no-install-recommends libzbar0 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir dronewq==1.0.1 numpy==2.2.6 matplotlib==3.10.1 rasterio==1.4.3 opencv-python-headless==4.12.0.88
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 && rm -rf /var/lib/apt/lists/*
COPY study.py /app/study.py
RUN mkdir -p /tmp/drone-import && cd /tmp/drone-import && python -c "import dronewq; from dronewq.ed_methods.dls_ed import DlsEd" && rm -r /tmp/drone-import
