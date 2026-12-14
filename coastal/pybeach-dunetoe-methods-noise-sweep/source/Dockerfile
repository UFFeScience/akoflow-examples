FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN pip install --no-cache-dir numpy==1.26.4 scipy==1.11.4 pandas==1.5.3 scikit-learn==1.3.2 joblib==1.3.2 matplotlib==3.7.5  && pip install --no-cache-dir --no-deps pybeach==0.1.3
WORKDIR /app
COPY study.py ./
