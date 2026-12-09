FROM debian:trixie-slim@sha256:ab3b3c8c5159eebfca4376430132d53c4d425f869c765ecbe47177a030da575d
RUN apt-get update && apt-get install -y --no-install-recommends r-base-core r-cran-data.table r-cran-assertthat r-cran-glue r-cran-stringr r-cran-zoo r-cran-jsonlite r-cran-ragg fonts-dejavu-core && rm -r /var/lib/apt/lists
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 R_DATATABLE_NUM_THREADS=1
COPY *.R COPYING UPSTREAM-LICENSE.md /app/
