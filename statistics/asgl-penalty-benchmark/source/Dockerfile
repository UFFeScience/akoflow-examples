FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg
RUN pip install --no-cache-dir --only-binary=:all: asgl==2.2.0 numpy==2.2.6 scipy==1.15.3 scikit-learn==1.6.1 matplotlib==3.10.3 pytest==8.3.5
RUN python -c 'from pathlib import Path; from urllib.request import urlretrieve; p=Path("/opt/asgl-reference"); (p/"tests").mkdir(parents=True); base="https://raw.githubusercontent.com/alvaromc317/asgl/7ee3284bc1a3816f29e4c6c8da1e9e2fa354d90e/"; [urlretrieve(base+f,p/f) for f in ("LICENSE","tests/data.csv","tests/data_logit.csv","tests/test_skmodels.py","tests/test_leakage.py")]'
COPY study.py /app/study.py
