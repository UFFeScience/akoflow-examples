FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
RUN pip install --no-cache-dir nodejs-wheel==22.15.0 matplotlib==3.10.3
RUN python -c 'import urllib.request,tarfile; urllib.request.urlretrieve("https://codeload.github.com/NON-GON/NON-GON-Library/tar.gz/e5f2cf4834436e95cf266ea2cd7063cf5556efd9","/tmp/nongon.tar.gz"); tarfile.open("/tmp/nongon.tar.gz").extractall("/opt",filter="data")' && mv /opt/NON-GON-Library-* /opt/nongon && cd /opt/nongon && npm ci --no-audit --no-fund && ./node_modules/.bin/esbuild src/index.ts --bundle --alias:three/src/math/MathUtils=three/src/math/MathUtils.js --platform=node --format=esm --outfile=dist/index.js && rm /tmp/nongon.tar.gz
COPY study.mjs report.py /app/
