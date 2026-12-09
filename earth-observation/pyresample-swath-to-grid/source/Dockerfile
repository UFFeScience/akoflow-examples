FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
RUN pip install --no-cache-dir pyresample==1.35.0 pyproj==3.7.2 pykdtree==1.4.3 shapely==2.1.2 configobj==5.0.9 donfig==0.8.1.post1 PyYAML==6.0.3 platformdirs==4.5.1 numpy==2.2.6 scipy==1.15.3 matplotlib==3.10.8
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
COPY benchmark.py /app/
