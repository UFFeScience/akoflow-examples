FROM julia:1.12-bookworm@sha256:83c49705e6702c8a6e674be67d3c57e489a50df3e50997c84da49b5594808563
ENV JULIA_PROJECT=/opt/eegle JULIA_DEPOT_PATH=/opt/depot JULIA_NUM_THREADS=1 JULIA_NUM_PRECOMPILE_TASKS=1 JULIA_PKG_PRECOMPILE_AUTO=0 OPENBLAS_NUM_THREADS=1
RUN julia --startup-file=no --pkgimages=no -e 'using Pkg; Pkg.add([Pkg.PackageSpec(url="https://github.com/Marco-Congedo/Eegle.jl", rev="fb6cab54ad3e940852a846d1ff419799c190200b"), Pkg.PackageSpec(name="JSON3")])'
RUN julia --startup-file=no --pkgimages=no -e 'using Eegle, JSON3'
ENV JULIA_PKG_OFFLINE=true
COPY study.jl /app/
