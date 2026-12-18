FROM rocker/r-ver:4.4.1@sha256:78cb94ce2db23aaaf7b546450fcf70b5a3f2ace5a9b5fa1f87217da329211312
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl && rm -rf /var/lib/apt/lists/*
# CRAN binaries come from the image's dated Posit Package Manager snapshot (jammy, 2024-10-30), so versions are fixed.
RUN Rscript -e 'p <- c("checkmate","cluster","dplyr","proxy","vegclust","ggwordcloud","ggpubr","factoextra","ggplot2","tibble","tidyselect","scales","tidyr","Matrix","jsonlite"); install.packages(p, Ncpus = 1L); stopifnot(all(vapply(p, requireNamespace, logical(1), quietly = TRUE)))'
# fuzzyclara 1.0.1 (MIT) at the commit verified in issue #1421, archive checked by SHA-256
RUN curl -fsSL -o /tmp/fz.tar.gz https://github.com/bauer-alex/fuzzyclara/archive/a6431062a82605d709fafe08f69420795cbfe734.tar.gz \
 && echo "7feaf5091f60b42c58dcd3d05333e03096d0a1100a734d473db10a74cb38dd8f  /tmp/fz.tar.gz" | sha256sum -c - \
 && R CMD INSTALL /tmp/fz.tar.gz && rm /tmp/fz.tar.gz \
 && Rscript -e 'stopifnot(as.character(packageVersion("fuzzyclara")) == "1.0.1")'
WORKDIR /app
COPY study.R /app/study.R
RUN chmod 0644 /app/study.R && Rscript -e 'invisible(parse("/app/study.R")); stopifnot(capabilities("png") || capabilities("cairo"))'
