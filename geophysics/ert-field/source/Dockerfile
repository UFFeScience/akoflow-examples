FROM python:3.11-slim-bookworm@sha256:0f6686ddd2ccdb042d2b5b15f1cc6f015b2fdf5dc159fcccd9d4ad9d70904898
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pygimli==1.6.1 matplotlib==3.10.8
ENV MPLBACKEND=Agg OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
COPY ert.py /app/
ADD https://raw.githubusercontent.com/gimli-org/example-data/3bab9c6b96a606e2ca12cbdafc8c7da4f1b73c67/ert/slagdump.ohm /data/slagdump.ohm
ADD https://raw.githubusercontent.com/gimli-org/example-data/3bab9c6b96a606e2ca12cbdafc8c7da4f1b73c67/ert/reciprocal.ohm /data/reciprocal.ohm
