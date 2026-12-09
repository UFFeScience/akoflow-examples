FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg TORCHTT_NO_CPP=1
RUN pip install --no-cache-dir --only-binary=:all: 'torch @ https://download-r2.pytorch.org/whl/cpu/torch-2.7.1%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl' numpy==2.2.6 scipy==1.15.3 opt_einsum==3.4.0 matplotlib==3.10.8 'setuptools>=78.1.1' wheel
RUN pip install --no-cache-dir --no-build-isolation --no-deps torchTT==0.6.0
COPY laplace.py /app/
