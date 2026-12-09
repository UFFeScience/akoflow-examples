FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg
RUN pip install --no-cache-dir riverlakenetwork==1.0.0 geopandas==1.0.1 shapely==2.1.0 numpy==2.2.6 scipy==1.15.3 pandas==2.2.3 networkx==3.5 matplotlib==3.10.1
COPY study.py fixture.py LICENSE /app/
