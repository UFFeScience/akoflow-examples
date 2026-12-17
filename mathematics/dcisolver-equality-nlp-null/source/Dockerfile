FROM julia@sha256:cc6164859777c586bb860fc7ba23484dad894bfa4bc5b2ca46eeef733e3d1a0a
ENV JULIA_NUM_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 JULIA_DEPOT_PATH=/opt/julia-depot PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl DEBIAN_FRONTEND=noninteractive
# Declared image-preparation downloads: Debian bookworm packages for the figure step (Python and Matplotlib) and the Julia packages DCISolver 0.5.2, ADNLPModels 0.8.15, NLPModels 0.21.12 and SolverCore 0.3.11 with its dependencies from the Julia General registry (versions recorded in /opt/julia-manifest.toml).
RUN apt-get -qq update && apt-get -qq install -y --no-install-recommends python3 python3-matplotlib python3-numpy && rm -rf /var/lib/apt/lists/* && dpkg-query -W > /opt/dpkg-list.txt
RUN JULIA_PKG_PRECOMPILE_AUTO=0 julia -e 'using Pkg; Pkg.add([PackageSpec(name="DCISolver", version="0.5.2"), PackageSpec(name="ADNLPModels", version="0.8.15"), PackageSpec(name="NLPModels", version="0.21.12"), PackageSpec(name="SolverCore", version="0.3.11")]); Pkg.status()' && cp /opt/julia-depot/environments/v1.11/Manifest.toml /opt/julia-manifest.toml
RUN julia -e 'using Pkg; Pkg.precompile(["ADNLPModels"])'
RUN julia -e 'using Pkg; Pkg.precompile()'
WORKDIR /app
COPY study.jl render.py ./
