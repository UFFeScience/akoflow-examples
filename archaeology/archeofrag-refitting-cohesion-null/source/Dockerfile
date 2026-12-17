FROM rocker/r-ver@sha256:78cb94ce2db23aaaf7b546450fcf70b5a3f2ace5a9b5fa1f87217da329211312
# Declared image-preparation downloads: R packages from the Posit Public Package Manager snapshot of rocker/r-ver 4.4.1 (2024-10-30) and the archeofrag 1.3.0 source tarball from CRAN, SHA-256 checked.
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends libglpk40 libxml2 && rm -rf /var/lib/apt/lists/* && dpkg-query -W libglpk40 libxml2
RUN Rscript -e "install.packages(c(\"igraph\",\"ggplot2\",\"jsonlite\"))" && Rscript -e "library(igraph); library(ggplot2)"
RUN Rscript -e "download.file(\"https://cran.r-project.org/src/contrib/archeofrag_1.3.0.tar.gz\", \"/tmp/archeofrag.tar.gz\", mode=\"wb\", quiet=TRUE)" && echo "761c9f25437125217fb3bd89e733ecd19ab5f455ce37da5c5333f3e7eab7559b  /tmp/archeofrag.tar.gz" | sha256sum -c - && R CMD INSTALL /tmp/archeofrag.tar.gz && rm /tmp/archeofrag.tar.gz
RUN Rscript -e "cat(sapply(c(\"archeofrag\",\"igraph\",\"ggplot2\",\"jsonlite\"), function(p) paste(p, as.character(packageVersion(p)))), sep=\"\n\")" > /opt/r-packages.txt
WORKDIR /app
COPY study.R ./
