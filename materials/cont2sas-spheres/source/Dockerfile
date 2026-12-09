FROM python:3.11.14-slim-bookworm@sha256:65a93d69fa75478d554f4ad27c85c1e69fa184956261b4301ebaf6dbb0a3543d
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg PYTHONPATH=/opt/cont2sas
RUN pip install --no-cache-dir numpy==2.2.6 scipy==1.15.3 matplotlib==3.10.3 h5py==3.13.0 mdtraj==1.11.0
RUN python -c 'from pathlib import Path; from urllib.request import urlretrieve; p=Path("/opt/cont2sas"); (p/"lib").mkdir(parents=True); [urlretrieve("https://raw.githubusercontent.com/hereon-GEMS/Cont2SAS/d5a05d512c5cca940601f6497c8fee5b1dc73374/"+f,p/f) for f in ("lib/scatt_cal.py","lib/struct_gen.py","LICENSE")]'
COPY study.py /app/study.py
