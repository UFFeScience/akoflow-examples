FROM python:3.14-slim-bookworm@sha256:8113e7fe6bf6713f1db2c837e440008dee31fa8455f28f7cc9b087044436edba
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 MPLBACKEND=Agg
RUN pip install --no-cache-dir --only-binary=:all: --no-deps spatialize==1.3.0 && pip install --no-cache-dir --only-binary=:all: numpy scipy pandas scikit-learn threadpoolctl rich matplotlib opencv-python-headless numba joblib
COPY study.py /app/study.py
