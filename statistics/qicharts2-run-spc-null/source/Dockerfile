FROM rocker/r-ver@sha256:78cb94ce2db23aaaf7b546450fcf70b5a3f2ace5a9b5fa1f87217da329211312
# Declared image-preparation downloads: R packages from the Posit Public Package Manager snapshot of rocker/r-ver 4.4.1 (2024-10-30) and the qicharts2 0.8.1 source tarball from CRAN, SHA-256 checked.
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
RUN Rscript -e "install.packages(c(\"ggplot2\",\"jsonlite\",\"scales\",\"dplyr\",\"tidyr\",\"magrittr\"))"
RUN Rscript -e "download.file(\"https://cran.r-project.org/src/contrib/qicharts2_0.8.1.tar.gz\", \"/tmp/qicharts2.tar.gz\", mode=\"wb\", quiet=TRUE)" && echo "8c76e4784a0816c6f0f6a2c42484ba2f4eed72666eef64164b8a846d874b4cc0  /tmp/qicharts2.tar.gz" | sha256sum -c - && R CMD INSTALL /tmp/qicharts2.tar.gz && rm /tmp/qicharts2.tar.gz
RUN Rscript -e "cat(sapply(c(\"qicharts2\",\"ggplot2\",\"jsonlite\"), function(p) paste(p, as.character(packageVersion(p)))), sep=\"\n\")" > /opt/r-packages.txt
WORKDIR /app
COPY study.R ./
