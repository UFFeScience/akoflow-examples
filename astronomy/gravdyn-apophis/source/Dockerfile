FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV JAX_PLATFORMS=cpu JAX_ENABLE_X64=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg XLA_FLAGS=--xla_cpu_multi_thread_eigen=false
RUN pip install --no-cache-dir gravdyn==0.1.3 jax==0.6.0 jaxlib==0.6.0 numpy==2.2.6 scipy==1.15.3 trimesh==4.7.4 rtree==1.4.1 matplotlib==3.10.1 pandas==2.2.3
COPY study.py shape_v.dat shape_f.dat GRAVDYN-LICENSE /app/
