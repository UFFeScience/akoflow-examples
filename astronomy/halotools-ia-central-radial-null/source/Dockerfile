FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
# Declared image-preparation downloads: Debian gcc/g++ (build only), the halotools 0.9.5 sdist (SHA-256 checked, compiled here) and its Python dependencies from PyPI, frozen in /opt/pip-freeze.txt.
RUN apt-get update && apt-get install -y --no-install-recommends gcc g++ && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir numpy==2.4.6 scipy==1.17.1 astropy==8.0.3 cython==3.3.2 h5py requests beautifulsoup4 setuptools matplotlib==3.11.2 extension-helpers setuptools_scm wheel
RUN printf "halotools==0.9.5 --hash=sha256:4407b1929be179012454d24cc755bc13328595a34e2dfb779d7a50225c73adb5\n" > /tmp/p.txt && pip install --no-cache-dir --no-deps --no-build-isolation --require-hashes -r /tmp/p.txt && pip freeze > /opt/pip-freeze.txt
WORKDIR /app
COPY study.py ./
