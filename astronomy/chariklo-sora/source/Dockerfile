FROM python:3.11-slim-bookworm@sha256:0f6686ddd2ccdb042d2b5b15f1cc6f015b2fdf5dc159fcccd9d4ad9d70904898
RUN pip install --no-cache-dir sora-astro==0.3.3 matplotlib==3.10.8 scipy==1.16.3
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
ADD https://raw.githubusercontent.com/riogroup/SORA/838fa41d9e4f2832a8da0c1b5034adfa229eee62/docs/SORA_guidelines.zip /tmp/guidelines.zip
RUN python -m zipfile -e /tmp/guidelines.zip /data && rm /tmp/guidelines.zip
COPY observations.json chariklo.py /app/
