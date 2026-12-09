FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS build
RUN apt-get update && apt-get install -y --no-install-recommends g++ cmake ninja-build ca-certificates curl && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir scikit-build-core==0.11.6 pybind11==2.13.6
RUN mkdir /nilt && curl -fsSL --retry 3 https://codeload.github.com/roliveira/nilt/tar.gz/d462b25fdf13962ffd4ed90b9e115c945ce977a2 | tar -xz -C /nilt --strip-components=1 && CMAKE_BUILD_PARALLEL_LEVEL=1 pip wheel --no-deps --no-build-isolation /nilt -w /wheels
FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
COPY --from=build /wheels/ /wheels/
RUN pip install --no-cache-dir numpy==2.2.6 matplotlib==3.10.8 /wheels/*.whl
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
COPY benchmark.py NILT-LICENSE /app/
