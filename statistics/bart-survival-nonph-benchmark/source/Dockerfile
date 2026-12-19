FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl NUMBA_CACHE_DIR=/tmp/numba PYTENSOR_FLAGS=base_compiledir=/tmp/pytensor HOME=/tmp
# C++ compiler for PyTensor (PyMC backend); without it PyTensor falls back to slow Python mode
RUN apt-get update && apt-get install -y --no-install-recommends g++ && rm -rf /var/lib/apt/lists/* && dpkg-query -W g++
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir --prefer-binary --no-deps -r requirements.txt
# bart-survival 0.2.5 (Apache-2.0), wheel verified against the PyPI SHA-256 recorded in issue #1423
RUN pip download --no-cache-dir --no-deps --only-binary=:all: bart-survival==0.2.5 -d /tmp/whl \
 && echo "175c7647f6cc07c4fc9023385d2341a659a45a06af369cb090e1e4202e98e063  /tmp/whl/bart_survival-0.2.5-py3-none-any.whl" | sha256sum -c - \
 && pip install --no-cache-dir --no-deps /tmp/whl/*.whl && rm -rf /tmp/whl && pip check \
 && python -c "from bart_survival import SurvBART; import lifelines; print(\"bart-survival ok\")"
COPY study.py ./
