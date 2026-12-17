FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl SCIKIT_LEARN_DATA=/opt/data/sklearn HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.1.2+cpu torchvision==0.16.2+cpu
RUN pip install --no-cache-dir opendataval==1.3.0 "numpy==1.25.2" "pandas==1.5.3" "scikit-learn==1.3.2" "matplotlib==3.8.4" "transformers==4.35.2"
WORKDIR /app
COPY fetch_data.py study.py ./
# Declared image-preparation download: OpenML "fried" via opendataval DataFetcher; SHA-256 recorded.
RUN python /app/fetch_data.py /opt/data
