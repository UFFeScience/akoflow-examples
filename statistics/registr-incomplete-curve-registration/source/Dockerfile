FROM rocker/r-ver:4.4.1@sha256:78cb94ce2db23aaaf7b546450fcf70b5a3f2ace5a9b5fa1f87217da329211312
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 R_LIBS_SITE=/usr/local/lib/R/site-library
RUN apt-get update && apt-get install -y --no-install-recommends cmake && rm -rf /var/lib/apt/lists/*
RUN apt-get update && apt-get install -y --no-install-recommends libicu-dev pkg-config libpcre2-dev libdeflate-dev liblzma-dev libbz2-dev zlib1g-dev && rm -rf /var/lib/apt/lists/*
RUN Rscript -e "options(repos=c(CRAN=\"https://packagemanager.posit.co/cran/2024-07-01\")); install.packages(c(\"registr\",\"ggplot2\",\"jsonlite\"), Ncpus=1)" && Rscript -e "library(registr); cat(as.character(packageVersion(\"registr\")),\"\n\")"
WORKDIR /app
COPY study.R ./
