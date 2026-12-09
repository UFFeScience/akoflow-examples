FROM rocker/r-ver:4.4.2@sha256:585ece96943ec010a870f9c569bb441ba262c5f93cb6d2c669f8ddd50db59d16 AS builder
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MAKEFLAGS=-j1
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl g++ gfortran make libcurl4-openssl-dev libssl-dev libuv1-dev && rm -rf /var/lib/apt/lists/*
RUN Rscript -e 'install.packages(c("progress","Rcpp","RcppArmadillo","testthat","glmnet","jsonlite"),repos="https://cloud.r-project.org",Ncpus=1L); stopifnot(all(vapply(c("progress","Rcpp","RcppArmadillo","testthat","glmnet","jsonlite"),requireNamespace,logical(1),quietly=TRUE)))'
RUN curl -fsSL https://cran.r-project.org/src/contrib/Archive/fastcpd/fastcpd_1.0.0.tar.gz -o /tmp/fastcpd.tar.gz || curl -fsSL https://cran.r-project.org/src/contrib/fastcpd_1.0.0.tar.gz -o /tmp/fastcpd.tar.gz
RUN R CMD INSTALL /tmp/fastcpd.tar.gz && rm /tmp/fastcpd.tar.gz
RUN find /usr/local/lib/R/site-library -name '*.so' -type f -exec strip --strip-debug '{}' + && \
    mkdir -p /tmp/runtime-libs && cp -L /usr/lib/x86_64-linux-gnu/libuv.so.1 /tmp/runtime-libs/

FROM rocker/r-ver:4.4.2@sha256:585ece96943ec010a870f9c569bb441ba262c5f93cb6d2c669f8ddd50db59d16
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
COPY --from=builder /tmp/runtime-libs/ /usr/lib/x86_64-linux-gnu/
COPY --from=builder /usr/local/lib/R/site-library/ /usr/local/lib/R/site-library/
COPY study.R /app/study.R
RUN Rscript -e 'stopifnot(as.character(packageVersion("fastcpd"))=="1.0.0",capabilities("cairo")); library(fastcpd); library(jsonlite); invisible(parse("/app/study.R"))'
