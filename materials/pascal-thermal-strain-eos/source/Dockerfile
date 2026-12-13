FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN pip install --no-cache-dir numpy==2.4.6 scipy==1.17.1 pandas==3.1.2 statsmodels==0.15.0 patsy==1.0.3 plotly==7.2.0 Flask==2.3.3 Jinja2==3.1.6 typing_extensions==4.16.0 matplotlib==3.11.2
WORKDIR /app
COPY fetch_sources.py study.py ./
# Declared image-preparation download: PASCal (MIT) at the pinned commit, installed headlessly (no Flask server is started).
RUN python /app/fetch_sources.py /opt/pascal && pip install --no-cache-dir --no-deps /opt/pascal
