FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 MPLBACKEND=Agg PYTHONPATH=/opt/trace
RUN python -m pip install --no-cache-dir numpy==2.2.6 scipy==1.15.3 pandas==2.2.3 netCDF4==1.7.2 xarray==2025.4.0 setuptools==80.4.0 matplotlib==3.10.1 pyyaml==6.0.2 tqdm==4.67.1 seawater==3.3.5 gsw==3.6.20 numba==0.61.2 shapely==2.1.0 geopandas==1.0.1 'https://codeload.github.com/mvdh7/PyCO2SYS/tar.gz/refs/tags/v2.0.0-b4'
RUN mkdir -p /opt/trace && python -c 'import urllib.request; urllib.request.urlretrieve("https://codeload.github.com/d-sandborn/TRACE/tar.gz/3e23778f6af6411e4e16d4c7e84c6a5bcf6ce581", "/tmp/trace.tar.gz")' && tar -xzf /tmp/trace.tar.gz -C /opt/trace --strip-components=1 && rm /tmp/trace.tar.gz
COPY study.py /app/study.py
