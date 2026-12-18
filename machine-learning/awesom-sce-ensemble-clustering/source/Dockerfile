FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl NUMBA_CACHE_DIR=/tmp/numba
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && pip check
# aweSOM pinned to commit 8591dbf5 (tag v1.12.0, MIT); NOT the unrelated PyPI package "awesom"
RUN pip install --no-cache-dir --no-deps "aweSOM @ https://github.com/tvh0021/aweSOM/archive/8591dbf5fac19a2e18026312e853ff056fd48d06.tar.gz#sha256=80eefb711aefb35009af61ad501c82f6bf476e5e2c8f9878e85533e724666b1c" \
 && python -c "import aweSOM, numba; from aweSOM import Lattice, sce; from aweSOM.make_sce_clusters import anchored_sce_labels; print(aweSOM.__version__, numba.__version__)"
COPY study.py ./
