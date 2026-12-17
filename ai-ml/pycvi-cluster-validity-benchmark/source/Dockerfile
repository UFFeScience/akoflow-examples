FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl NUMBA_CACHE_DIR=/tmp/numba
RUN pip install --no-cache-dir "numpy==2.2.6" "scipy==1.17.1" "scikit-learn==1.9.1" "pandas==3.1.2" "numba==0.68.1" "llvmlite==0.50.0"
RUN pip install --no-cache-dir "aeon==1.7.0" "matplotlib==3.10.8"
RUN pip install --no-cache-dir --no-deps "https://github.com/nglm/pycvi/archive/01a78ae6a47763097d14445f33e9e14021cfe66b.tar.gz#sha256=3e6cf1a3094b9eb142145f72a09eb979ddfa97d9b86d96fe40d4481f1ba7b278"
WORKDIR /app
COPY study.py ./
RUN python -c "import pycvi, aeon, sklearn; from pycvi.cvi import CVIs; print(len(CVIs))"
