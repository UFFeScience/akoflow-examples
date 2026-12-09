FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
RUN pip install --no-cache-dir flopy==3.12.0 pandas==2.3.3 numpy==2.2.6 scipy==1.15.3 matplotlib==3.10.8
RUN python -c "import pathlib,shutil,urllib.request,zipfile; url='https://github.com/MODFLOW-ORG/modflow6/releases/download/6.7.0/mf6.7.0_linux.zip'; urllib.request.urlretrieve(url,'/tmp/mf6.zip'); z=zipfile.ZipFile('/tmp/mf6.zip'); binary=next(n for n in z.namelist() if n.endswith('/bin/mf6')); out=pathlib.Path('/usr/local/bin/mf6'); shutil.copyfileobj(z.open(binary),out.open('wb')); out.chmod(0o755); pathlib.Path('/tmp/mf6.zip').unlink()" && mf6 -v
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
COPY benchmark.py /app/
