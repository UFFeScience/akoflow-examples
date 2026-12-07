FROM rocker/r-ver:4.4.2@sha256:585ece96943ec010a870f9c569bb441ba262c5f93cb6d2c669f8ddd50db59d16

ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl g++ make libcurl4-openssl-dev libssl-dev libxml2-dev \
    && rm -rf /var/lib/apt/lists/*

RUN Rscript -e 'install.packages(c("Rcpp", "RcppArmadillo", "RcppEigen", "TMB", "reformulas", "jsonlite"), repos="https://cloud.r-project.org")'

COPY vendor/unmarked_1.5.2.tar.gz /tmp/unmarked_1.5.2.tar.gz
RUN echo '4ec0e85955ecd9e683fc281db31c78007cd18d73284ddf8b102087a06f7505c0  /tmp/unmarked_1.5.2.tar.gz' | sha256sum -c - \
    && R CMD INSTALL /tmp/unmarked_1.5.2.tar.gz \
    && rm /tmp/unmarked_1.5.2.tar.gz

COPY data/ /app/data/
COPY workflow.R /app/workflow.R
