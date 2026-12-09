FROM python:3.14-slim-bookworm@sha256:b295aff0442bf828c71e01c8e6f4eab2076635fd84acc31099132efda6baffb7
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg
RUN pip install --no-cache-dir trainsum==0.0.5 numpy==2.4.0 h5py==3.15.1 matplotlib==3.10.8
COPY study.py /app/study.py
