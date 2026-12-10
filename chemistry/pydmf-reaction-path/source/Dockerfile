FROM mambaorg/micromamba:1.5.10-bookworm-slim@sha256:e3797091302382ea841498bc93a7b0a50f7c1448333d5e946d2d1608d0c5f43d
USER root
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
# Declared image-preparation download: conda-forge packages (cyipopt needs the IPOPT library) and PyDMF from PyPI.
RUN micromamba install -y -q -n base -c conda-forge python=3.11.18 cyipopt=1.7.0 numpy=2.4.6 scipy=1.17.1 ase=3.30.0 matplotlib=3.11.2 pip \
 && /opt/conda/bin/pip install --no-cache-dir pydmf==1.2.2 \
 && micromamba clean -a -y
WORKDIR /app
COPY study.py ./
