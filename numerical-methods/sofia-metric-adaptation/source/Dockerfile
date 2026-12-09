FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
RUN pip install --no-cache-dir numpy==2.2.6 scipy==1.15.3 matplotlib==3.10.8 numba==0.61.2 imageio==2.37.2 'sofia-mesh @ https://codeload.github.com/youssef-mesri/sofia-mesh/tar.gz/ec7bda7af42804297718127db0715c5a91b10e8b'
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 MPLBACKEND=Agg
COPY mesh.py /app/
