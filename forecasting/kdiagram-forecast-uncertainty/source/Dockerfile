FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
ARG KD_SHA256=dbf85dec0cd0ba4cbaa3ff0c00d204f92c93dc41d8dc55597bd0cb019a29739f
RUN pip download --no-cache-dir --no-deps --only-binary=:all: -d /tmp/w k-diagram==1.4.3 \
 && echo "${KD_SHA256}  /tmp/w/k_diagram-1.4.3-py3-none-any.whl" | sha256sum -c - \
 && pip install --no-cache-dir --no-deps /tmp/w/k_diagram-1.4.3-py3-none-any.whl && pip check && rm -rf /tmp/w \
 && python -c "import kdiagram; assert kdiagram.__version__==\"1.4.3\""
COPY study.py ./
