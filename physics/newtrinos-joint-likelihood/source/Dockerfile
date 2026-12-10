FROM julia:1.11-bookworm@sha256:3d988e1335f50700451295adf0620a9d7fc855f4e70f74d3b766b88807391678
ENV JULIA_NUM_THREADS=1 JULIA_NUM_PRECOMPILE_TASKS=1 OPENBLAS_NUM_THREADS=1 JULIA_DEPOT_PATH=/opt/depot JULIA_PROJECT=/app
WORKDIR /app
RUN JULIA_PKG_PRECOMPILE_AUTO=0 julia --startup-file=no --compiled-modules=existing -e 'using Pkg; Pkg.add([PackageSpec(name="Newtrinos", version=v"0.1.1"), PackageSpec(name="DensityInterface"), PackageSpec(name="CairoMakie")])'
RUN julia --startup-file=no --pkgimages=no -O0 -e 'using Newtrinos, DensityInterface, CairoMakie; @assert isdefined(Newtrinos, :deepcore) && isdefined(Newtrinos, :dayabay)'
COPY study.jl ./
