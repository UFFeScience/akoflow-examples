FROM rocker/r-ver:4.4.1@sha256:78cb94ce2db23aaaf7b546450fcf70b5a3f2ace5a9b5fa1f87217da329211312
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LANG=en_US.UTF-8
RUN Rscript -e "options(repos=c(CRAN=\"https://cloud.r-project.org\")); install.packages(\"remotes\"); remotes::install_version(\"polyCub\",\"0.9.4\"); remotes::install_version(\"jsonlite\",\"1.8.8\"); remotes::install_version(\"spatstat.geom\",\"3.3-2\"); stopifnot(packageVersion(\"polyCub\")==\"0.9.4\")" 
WORKDIR /app
COPY study.R ./
