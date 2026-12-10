FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 NUMBA_CACHE_DIR=/tmp/numba MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN pip install --no-cache-dir segregation==2.6.0 geopandas==1.2.1 libpysal==4.15.1 numpy==2.5.5 pandas==3.1.2 matplotlib==3.11.2 scipy==1.18.1 shapely==2.2.0 joblib==1.6.0
WORKDIR /app
COPY study.py ./
