FROM python:3.11-slim-bookworm@sha256:0f6686ddd2ccdb042d2b5b15f1cc6f015b2fdf5dc159fcccd9d4ad9d70904898
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir plantcv==4.11.3 pillow==11.3.0
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
ADD https://codeload.github.com/danforthcenter/plantcv-tutorial-segment-image-series/tar.gz/e1f7d098bc46b60035c9100e986ae1c0fb19b1d6 /tmp/tutorial.tar.gz
RUN mkdir /data && tar -xzf /tmp/tutorial.tar.gz --strip-components=1 -C /data && rm /tmp/tutorial.tar.gz
COPY rosettes.py /app/
