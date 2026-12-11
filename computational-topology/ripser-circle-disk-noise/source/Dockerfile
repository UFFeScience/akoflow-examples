FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl DEBIAN_FRONTEND=noninteractive
# Declared image-preparation downloads: g++ (removed after use), the pinned Ripser v1.2.1 source files (hashes checked; the only change is printing intervals with 9 significant digits instead of 6, which round-trips the float32 values Ripser uses), and the pinned Python wheels.
RUN apt-get -qq update && apt-get -qq install -y --no-install-recommends g++ \
 && python -c "import urllib.request as u,hashlib;b='https://raw.githubusercontent.com/Ripser/ripser/eacd8ce28682b53227ac62c3a807686d8b5d0e1c/';[open('/tmp/'+n,'wb').write(u.urlopen(b+n,timeout=60).read()) for n in ('ripser.cpp','COPYING.txt')];h={n:hashlib.sha256(open('/tmp/'+n,'rb').read()).hexdigest() for n in ('ripser.cpp','COPYING.txt')};assert h=={'ripser.cpp':'922263c8475356f1f64c22467607aad1332b29fbc23c0936ea3216220df4169a','COPYING.txt':'5aab2f524181a693f3a8494069255323a48a194f0b329d3218b5f6626230e520'},h" \
 && sha256sum /tmp/ripser.cpp > /opt/ripser-upstream-sha256.txt \
 && sed -i 's|^#include <fstream>|#include <fstream>\n#include <iomanip>|; s|^int main(int argc, char\*\* argv) {|&\n\tstd::cout << std::setprecision(9);|' /tmp/ripser.cpp && grep -c 'std::setprecision(9)' /tmp/ripser.cpp \
 && sha256sum /tmp/ripser.cpp > /opt/ripser-patched-sha256.txt && cp /tmp/ripser.cpp /opt/ripser-patched.cpp \
 && g++ -std=c++11 -O3 -Ofast -D NDEBUG -o /opt/ripser /tmp/ripser.cpp && mkdir -p /opt/licenses && cp /tmp/COPYING.txt /opt/licenses/ripser-COPYING.txt && sha256sum /opt/ripser > /opt/ripser-binary-sha256.txt \
 && apt-get -qq purge -y g++ && apt-get -qq autoremove -y && rm -rf /var/lib/apt/lists/* /tmp/ripser.cpp /tmp/COPYING.txt
RUN pip install --no-cache-dir numpy==2.4.6 matplotlib==3.11.2 gudhi==3.13.0 && pip freeze > /opt/pip-freeze.txt
WORKDIR /app
COPY study.py ./
