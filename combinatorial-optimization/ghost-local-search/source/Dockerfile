FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS builder
RUN apt-get update && apt-get install -y --no-install-recommends g++ cmake
RUN apt-get install -y --no-install-recommends make
RUN mkdir /src && python -c "from urllib.request import urlretrieve; urlretrieve('https://codeload.github.com/richoux/GHOST/tar.gz/fecc77a1e7496103b5f5cbd024bcba4e3f1994c1', '/tmp/ghost.tar.gz')" && tar xzf /tmp/ghost.tar.gz -C /src --strip-components=1
RUN cmake -S /src -B /tmp/build -DCMAKE_BUILD_TYPE=Release && cmake --build /tmp/build --target ghost_static --parallel 1
COPY solve.cpp /tmp/
RUN g++ -std=c++20 -O2 -pthread -static-libstdc++ -static-libgcc -I/src/include -I/src /tmp/solve.cpp /tmp/build/libghost_static.a -o /tmp/ghost-benchmark
FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
RUN pip install --no-cache-dir --only-binary=:all: matplotlib==3.10.8 numpy==2.2.6
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
COPY --from=builder /tmp/ghost-benchmark /app/
COPY bench.py GHOST-LICENSE /app/
