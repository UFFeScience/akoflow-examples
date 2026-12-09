FROM rust:1.93-slim-bookworm@sha256:5b9332190bb3b9ece73b810cd1f1e9f06343b294ce184bcb067f0747d7d333ea AS builder
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl gcc libc6-dev && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/spectroxide
RUN curl -fLsS https://codeload.github.com/bakerem/spectroxide/tar.gz/99b611719767cf1ac62853148cfb8be0022c449e | tar -xz --strip-components=1
ENV CARGO_BUILD_JOBS=1 CARGO_PROFILE_RELEASE_LTO=false CARGO_PROFILE_RELEASE_CODEGEN_UNITS=4
RUN cargo build --release --bin spectroxide

FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 RAYON_NUM_THREADS=1 MPLBACKEND=Agg PYTHONPATH=/opt/spectroxide/python
RUN pip install --no-cache-dir numpy==2.2.6 scipy==1.15.3 matplotlib==3.10.1
COPY --from=builder /opt/spectroxide/target/release/spectroxide /opt/spectroxide/target/release/spectroxide
COPY --from=builder /opt/spectroxide/python/spectroxide /opt/spectroxide/python/spectroxide
COPY --from=builder /opt/spectroxide/data /opt/spectroxide/data
COPY --from=builder /opt/spectroxide/LICENSE /opt/spectroxide/LICENSE
COPY study.py /app/study.py
