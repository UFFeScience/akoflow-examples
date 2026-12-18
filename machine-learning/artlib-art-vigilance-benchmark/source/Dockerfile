FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl NUMBA_CACHE_DIR=/tmp/numba
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir --prefer-binary -r requirements.txt
# artlib 0.1.12 (MIT), cp311 manylinux wheel verified against the PyPI SHA-256 recorded in issue #1419
RUN pip download --no-cache-dir --no-deps --only-binary=:all: artlib==0.1.12 -d /tmp/whl \
 && echo "55d672b50e709a82d2d722df5af334b7d960487ffbafc4f85b766e8b3410299c  /tmp/whl/artlib-0.1.12-cp311-cp311-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl" | sha256sum -c - \
 && pip install --no-cache-dir --no-deps /tmp/whl/*.whl && rm -rf /tmp/whl && pip check \
 && python -c "from artlib import FuzzyART, GaussianART, HypersphereART; import artlib; print('artlib ok')"
COPY study.py ./
