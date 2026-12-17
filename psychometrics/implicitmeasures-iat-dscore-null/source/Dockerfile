FROM rocker/r-ver:4.4.1@sha256:78cb94ce2db23aaaf7b546450fcf70b5a3f2ace5a9b5fa1f87217da329211312
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LANG=en_US.UTF-8
RUN Rscript -e "install.packages(\"jsonlite\"); stopifnot(packageVersion(\"jsonlite\")==\"1.8.9\")"
RUN Rscript -e "install.packages(\"implicitMeasures\"); stopifnot(packageVersion(\"implicitMeasures\")==\"0.2.1\")"
WORKDIR /app
COPY study.R ./
