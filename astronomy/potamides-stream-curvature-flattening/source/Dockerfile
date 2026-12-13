FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV JAX_PLATFORM_NAME=cpu OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PIP_NO_CACHE_DIR=1 PIP_ROOT_USER_ACTION=ignore XLA_FLAGS="--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=1"
RUN pip install potamides==1.0.2 matplotlib==3.11.2
RUN python -c "import potamides, jax; print(potamides.__version__)"
WORKDIR /app
COPY study.py ./
