FROM debian:12-slim@sha256:311f7a192fd9a92b165a86b32fa3aae9005b11849bfb1db2d4fd784559ee464f
RUN apt-get update && apt-get install -y --no-install-recommends r-base-core r-cran-tmb r-cran-viridislite g++ make ca-certificates fonts-dejavu-core && apt-get clean
WORKDIR /app
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
COPY model.cpp LICENSE-AgePopDenom.md ./
RUN Rscript -e 'TMB::compile("model.cpp", flags="-O0 -g0")'
COPY study.R ./
