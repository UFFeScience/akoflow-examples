FROM julia@sha256:cc6164859777c586bb860fc7ba23484dad894bfa4bc5b2ca46eeef733e3d1a0a
ENV JULIA_NUM_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 JULIA_DEPOT_PATH=/opt/julia-depot PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl DEBIAN_FRONTEND=noninteractive
# Declared image-preparation downloads: Debian bookworm packages for the figure step (Python and Matplotlib) and, from the
# Julia General registry, KeemenaPreprocessing 0.1.2 (MIT, tag v0.1.2 = d5577601), KeemenaSubwords 0.1.0, JLD2 0.5.15,
# StatsBase 0.34.14, SHA 0.7.0 and the upstream test dependencies Aqua 0.8.19 and BenchmarkTools 1.8.0 (full manifest in /opt/julia-manifest.toml).
RUN apt-get -qq update && apt-get -qq install -y --no-install-recommends python3 python3-matplotlib python3-numpy && rm -rf /var/lib/apt/lists/* && dpkg-query -W > /opt/dpkg-list.txt
RUN JULIA_PKG_PRECOMPILE_AUTO=0 julia -e 'using Pkg; Pkg.add([PackageSpec(name="KeemenaPreprocessing", version="0.1.2"), PackageSpec(name="KeemenaSubwords", version="0.1.0"), PackageSpec(name="JLD2", version="0.5.15"), PackageSpec(name="StatsBase", version="0.34.14"), PackageSpec(name="SHA", version="0.7.0")]); Pkg.status()'
RUN JULIA_PKG_PRECOMPILE_AUTO=0 julia -e 'using Pkg; Pkg.add([PackageSpec(name="Aqua", version="0.8.19"), PackageSpec(name="BenchmarkTools", version="1.8.0")]); Pkg.status()' && cp /opt/julia-depot/environments/v1.11/Manifest.toml /opt/julia-manifest.toml
RUN julia -e 'using Pkg; Pkg.precompile()'
WORKDIR /app
COPY study.jl render.py ./
