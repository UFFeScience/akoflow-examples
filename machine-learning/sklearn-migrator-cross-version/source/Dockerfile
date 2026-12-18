FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
WORKDIR /app
COPY requirements-src.txt requirements-dst.txt ./
RUN python -m venv /venv/src && /venv/src/bin/pip install --no-cache-dir -r requirements-src.txt
RUN python -m venv /venv/dst && /venv/dst/bin/pip install --no-cache-dir -r requirements-dst.txt
ARG MIGRATOR_SHA256=6f1a480c026ae994325a35ee1e63d7e048aa567824892f44e12d2f0e71ebd972
RUN /venv/dst/bin/pip download --no-cache-dir --no-deps --only-binary=:all: -d /tmp/w sklearn-migrator==1.0.0 \
 && echo "${MIGRATOR_SHA256}  /tmp/w/sklearn_migrator-1.0.0-py3-none-any.whl" | sha256sum -c - \
 && for v in src dst; do /venv/$v/bin/pip install --no-cache-dir --no-deps /tmp/w/sklearn_migrator-1.0.0-py3-none-any.whl && /venv/$v/bin/pip check; done \
 && rm -rf /tmp/w && /venv/src/bin/python -c "import sklearn_migrator, sklearn; assert sklearn.__version__=='1.4.2'" \
 && /venv/dst/bin/python -c "import sklearn_migrator, sklearn, matplotlib; assert sklearn.__version__=='1.6.1'"
COPY study.py ./
