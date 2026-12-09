FROM python:3.11-slim-bookworm@sha256:0f6686ddd2ccdb042d2b5b15f1cc6f015b2fdf5dc159fcccd9d4ad9d70904898
RUN pip install --no-cache-dir verde==1.9.0 pyproj==3.7.2 matplotlib==3.10.8
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
ADD https://raw.githubusercontent.com/fatiando/verde/db3cdf21ef1bd1d66dab803f9bbb2650314e33f7/data/california-gps.csv.xz /data/california-gps.csv.xz
COPY gps.py /app/
