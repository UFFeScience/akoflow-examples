FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV JAX_PLATFORM_NAME=cpu OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PIP_NO_CACHE_DIR=1 PIP_ROOT_USER_ACTION=ignore XLA_FLAGS="--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=1"
RUN pip install numpy==2.5.5 scipy==1.18.1
RUN pip install jax==0.12.1 jaxlib==0.12.1 flax==0.12.12
RUN pip install autopdex==1.2.0 meshio==5.3.5 matplotlib==3.11.2
RUN python -c "import autopdex, jax; print(jax.__version__)"
WORKDIR /app
COPY study.py ./
