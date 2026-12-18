FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
WORKDIR /app
COPY requirements.txt ./
# Complete pinned dependency set installed with --no-deps: the optional torch / transformers stack is not needed by the study
RUN pip install --no-cache-dir --no-deps --prefer-binary -r requirements.txt
# explabox 1.0.3 (LGPL-3.0), wheel verified against the PyPI SHA-256 recorded in issue #1418
RUN pip download --no-cache-dir --no-deps --only-binary=:all: explabox==1.0.3 -d /tmp/whl \
 && echo "eeac7d94a1a7332a6ff17408089c1b3369577828e0db7f0c6c8f624ec6320543  /tmp/whl/explabox-1.0.3-py3-none-any.whl" | sha256sum -c - \
 && pip install --no-cache-dir --no-deps /tmp/whl/explabox-1.0.3-py3-none-any.whl && rm -rf /tmp/whl \
 && python -c "from explabox import Explabox, import_data, import_model; import text_sensitivity, sklearn; print(sklearn.__version__)"
COPY study.py shim.py ./
