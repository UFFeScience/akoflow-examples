FROM debian@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl NUMBA_CACHE_DIR=/tmp/numba DEBIAN_FRONTEND=noninteractive
# Declared image-preparation downloads: Debian trixie packages (Python 3.13 and GDAL bindings; xarray-spatial needs Python >= 3.12) and Python wheels from PyPI. The pdemtools 1.2.6 wheel is SHA-256 checked. pdemtools imports sliderule and pystac-client without declaring them, so they are installed explicitly.
RUN apt-get -qq update && apt-get -qq install -y --no-install-recommends python3 python3-venv python3-pip && rm -rf /var/lib/apt/lists/*
RUN apt-get -qq update && apt-get -qq install -y --no-install-recommends python3-gdal && rm -rf /var/lib/apt/lists/*
RUN apt-get -qq update && apt-get -qq install -y --no-install-recommends libgl1 libglib2.0-0t64 libxcb1 && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv --system-site-packages /opt/venv
RUN printf "pdemtools==1.2.6 --hash=sha256:2a429256b149511f77bf92549442ab462604c75b652a71663ddf7fc4e28b9998\n" > /tmp/p.txt && /opt/venv/bin/pip install --no-cache-dir --no-deps --require-hashes -r /tmp/p.txt
RUN /opt/venv/bin/pip install --no-cache-dir pdemtools==1.2.6 sliderule==5.9.1 pystac-client==0.9.1 matplotlib==3.11.2 && /opt/venv/bin/pip freeze > /opt/pip-freeze.txt && dpkg-query -W > /opt/dpkg-list.txt
WORKDIR /app
COPY study.py ./
