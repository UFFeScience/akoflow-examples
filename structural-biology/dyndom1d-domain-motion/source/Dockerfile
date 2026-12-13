FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN pip install --no-cache-dir numpy==2.5.5 scipy==1.18.1 scikit-learn==1.10.0 gemmi==0.7.5 matplotlib==3.11.2
RUN python -c "import urllib.request,tarfile,io;d=urllib.request.urlopen('https://github.com/steven-hayward/DynDom1D_Python/archive/86f76762216921c914fbc4b682a3ab710f107ce8.tar.gz').read();t=tarfile.open(fileobj=io.BytesIO(d));t.extractall('/tmp/x')" \
 && mkdir -p /opt/dyndom && cp /tmp/x/*/src/DynDom1D_Python/*.py /opt/dyndom/ && rm -rf /tmp/x
WORKDIR /app
COPY study.py ./
