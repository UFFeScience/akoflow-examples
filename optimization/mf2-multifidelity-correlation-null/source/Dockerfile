FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
# Declared image-preparation downloads: the mf2 2022.6.0 wheel (SHA-256 checked) and Python dependencies from PyPI at the versions frozen in /opt/pip-freeze.txt.
RUN printf "mf2==2022.6.0 --hash=sha256:54b2364cb3f0a792f697baf47d8a7b3354f0088e2cdadef124883adb2016a3bc\n" > /tmp/p.txt && pip install --no-cache-dir --no-deps --require-hashes -r /tmp/p.txt
RUN pip install --no-cache-dir numpy==2.4.6 scipy==1.17.1 matplotlib==3.11.2 setuptools==80.9.0 six==1.17.0 && pip freeze > /opt/pip-freeze.txt
WORKDIR /app
COPY study.py ./
