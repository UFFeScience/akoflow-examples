FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
ARG CE_SHA256=9db0491e5c7dd1f00f54bd290a6909c31eec2300d96ef9adacfa8001a5c853d7
RUN pip download --no-cache-dir --no-deps --only-binary=:all: -d /tmp/w category-encoders==2.13.0 \
 && echo "${CE_SHA256}  /tmp/w/category_encoders-2.13.0-py3-none-any.whl" | sha256sum -c - \
 && pip install --no-cache-dir --no-deps /tmp/w/category_encoders-2.13.0-py3-none-any.whl && pip check && rm -rf /tmp/w \
 && python -c "import category_encoders as ce, sklearn; assert ce.__version__==\"2.13.0\" and sklearn.__version__==\"1.6.1\""
COPY study.py ./
