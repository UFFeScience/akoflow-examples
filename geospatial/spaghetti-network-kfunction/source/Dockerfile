FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN pip install --no-cache-dir spaghetti==1.7.6 numpy==2.4.6 geopandas==1.2.1 shapely==2.2.0 libpysal==4.14.1 scipy==1.17.1 matplotlib==3.11.2 pandas==3.1.2 pyproj==3.7.2
WORKDIR /app
COPY study.py ./
