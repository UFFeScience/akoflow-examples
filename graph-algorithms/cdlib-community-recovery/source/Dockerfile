FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
RUN pip install --no-cache-dir cdlib==0.4.1 pandas==2.3.3 networkx==3.5 python-igraph==0.11.9 leidenalg==0.10.2 python-louvain==0.16 scikit-learn==1.7.2 numpy==2.2.6 scipy==1.15.3 matplotlib==3.10.8
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
COPY benchmark.py /app/
