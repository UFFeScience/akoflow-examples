FROM python:3.11-slim-bookworm@sha256:0f6686ddd2ccdb042d2b5b15f1cc6f015b2fdf5dc159fcccd9d4ad9d70904898
RUN pip install --no-cache-dir harmonica==0.7.0 verde==1.9.0 boule==0.7.0 netCDF4==1.7.3 matplotlib==3.10.8
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1
ADD https://github.com/compgeolab/australia-gravity-data/releases/download/v1.0/australia-ground-gravity.nc /data/australia-ground-gravity.nc
RUN pip install --no-cache-dir pyproj==3.7.2
COPY stage.py gravity.py /app/
