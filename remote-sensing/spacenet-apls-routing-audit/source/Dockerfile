FROM debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl DEBIAN_FRONTEND=noninteractive
# Declared image-preparation downloads: Debian bookworm packages at the versions recorded below (installed in several layers so a slow build can resume), and the pure-Python utm package.
RUN apt-get -qq update && apt-get -qq install -y --no-install-recommends python3 python3-pip=23.0.1+dfsg-1 python3-numpy=1:1.24.2-1+deb12u1 python3-scipy=1.10.1-2 && rm -rf /var/lib/apt/lists/*
RUN apt-get -qq update && apt-get -qq install -y --no-install-recommends python3-pandas=1.5.3+dfsg-2 python3-matplotlib=3.6.3-1+b1 python3-networkx=2.8.8-1 python3-shapely=1.8.5-2+b1 && rm -rf /var/lib/apt/lists/*
RUN apt-get -qq update && apt-get -qq install -y --no-install-recommends python3-gdal=3.6.2+dfsg-1+b2 python3-pyproj=3.4.1-1+b1 python3-rasterio=1.3.5-1+b1 python3-rtree=1.0.1-1 && rm -rf /var/lib/apt/lists/*
RUN apt-get -qq update && apt-get -qq install -y --no-install-recommends python3-skimage=0.19.3-8 python3-opencv=4.6.0+dfsg-12 python3-geopandas=0.12.2-1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --break-system-packages utm==0.7.0 && dpkg-query -W > /opt/dpkg-list.txt
WORKDIR /app
COPY upstream/ /app/apls-pristine/
COPY apply_compat.py study.py ./
RUN python3 apply_compat.py
