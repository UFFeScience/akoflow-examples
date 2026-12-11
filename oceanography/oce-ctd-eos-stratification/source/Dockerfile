FROM rocker/r-ver:4.4.1@sha256:78cb94ce2db23aaaf7b546450fcf70b5a3f2ace5a9b5fa1f87217da329211312
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LANG=en_US.UTF-8
# oce 1.8-4 is newer than the pinned binary snapshot: install the CRAN source tarball and record its SHA-256.
RUN Rscript -e 'download.file("https://cran.r-project.org/src/contrib/oce_1.8-4.tar.gz","/tmp/oce.tar.gz",mode="wb")' && sha256sum /tmp/oce.tar.gz | tee /opt/oce_1.8-4.sha256
RUN Rscript -e 'options(repos=c(CRAN="https://packagemanager.posit.co/cran/__linux__/jammy/2025-09-01")); install.packages(c("gsw","Rcpp")); install.packages("/tmp/oce.tar.gz", repos=NULL, type="source")' && rm /tmp/oce.tar.gz
RUN Rscript -e 'print(packageVersion("oce")); print(packageVersion("gsw")); stopifnot(packageVersion("oce")=="1.8.4")'
WORKDIR /app
COPY study.R ./
