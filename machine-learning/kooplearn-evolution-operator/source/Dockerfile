FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
ARG KOOPLEARN_SHA256=8187bbc9dcc773699c9fb8b35c4f6277ba05463c10f6c5d5ae60dd1433ab6512
RUN pip download --no-cache-dir --no-deps --only-binary=:all: -d /tmp/w kooplearn==2.0.3 \
 && echo "${KOOPLEARN_SHA256}  /tmp/w/kooplearn-2.0.3-py3-none-any.whl" | sha256sum -c - \
 && pip install --no-cache-dir --no-deps /tmp/w/kooplearn-2.0.3-py3-none-any.whl && rm -rf /tmp/w \
 && python -c "import kooplearn.kernel, kooplearn.linear_model, kooplearn.datasets" && pip check
COPY study.py ./
