FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN pip install --no-cache-dir pysindy==2.1.0 numpy==2.4.6 scipy==1.17.1 scikit-learn==1.9.1 matplotlib==3.11.2 derivative==0.6.3 cloudpickle==3.1.3 contourpy==1.3.3 cycler==0.12.1 fonttools==4.69.1 importlib_metadata==10.2.0 joblib==1.6.0 kiwisolver==1.5.1 lazy-importer==0.1.0 narwhals==2.31.0 packaging==26.4 pillow==13.0.0 pyparsing==3.3.4 python-dateutil==4.0.0 threadpoolctl==3.8.0 typing_extensions==4.16.0 tzdata==2026.6 zipp==4.1.2
WORKDIR /app
COPY study.py ./
