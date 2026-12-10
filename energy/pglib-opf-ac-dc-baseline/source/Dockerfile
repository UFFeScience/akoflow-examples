FROM julia:1.10-bookworm@sha256:40a62c74bc6500c0bb9e93a5dcbfbedeae89ede3d74a9d7bec72b2964e6bce0e
ENV JULIA_DEPOT_PATH=/opt/depot JULIA_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-numpy python3-matplotlib curl ca-certificates && rm -rf /var/lib/apt/lists/*
RUN julia -e "using Pkg; Pkg.add([PackageSpec(name=\"PowerModels\", version=\"0.19.9\"), PackageSpec(name=\"Ipopt\", version=\"1.4.1\"), PackageSpec(name=\"JSON\")]); using PowerModels, Ipopt, JSON" && chmod -R a+rX /opt/depot
WORKDIR /app
COPY solve.jl study.py ./
# Declared image-preparation download: the two pinned PGLib-OPF cases, verified by SHA-256.
RUN mkdir -p /opt/data && cd /opt/data && for c in case14_ieee case30_ieee; do curl -fsSL -o pglib_opf_$c.m https://raw.githubusercontent.com/power-grid-lib/pglib-opf/dc6be4b2f85ca0e776952ec22cbd4c22396ea5a3/pglib_opf_$c.m; done && printf "%s  pglib_opf_case14_ieee.m\n%s  pglib_opf_case30_ieee.m\n" bd5c568621de65e4b0922317010868bc7fa94173807faa10ea8fdbbe77c28106 cae3290639d989731d32428aacf30c0b918bc91db73bc54791f3aa62d3f76c70 > SHA256SUMS && sha256sum -c SHA256SUMS
