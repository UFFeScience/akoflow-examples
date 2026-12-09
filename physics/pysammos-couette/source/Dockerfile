FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 MPLBACKEND=Agg PYTHONPATH=/opt/pysammos
RUN pip install --no-cache-dir numpy==2.2.6 scipy==1.15.3 matplotlib==3.10.3 numba==0.61.2
RUN python -c 'from pathlib import Path; from urllib.request import urlretrieve; p=Path("/opt/pysammos"); fs=("LICENSE","pysammos/__init__.py","pysammos/spatial_weights/kernels.py","pysammos/macroscopic_fields/gridded/scalars.py"); [(p/f).parent.mkdir(parents=True,exist_ok=True) or urlretrieve("https://raw.githubusercontent.com/Claudia-Elijas/pysammos/1abef185aa7f0e20aa406f465c184ba5b0fda160/"+f,p/f) for f in fs]'
COPY study.py /app/study.py
