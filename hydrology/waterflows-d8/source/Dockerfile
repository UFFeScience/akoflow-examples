FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS plotting
RUN pip install --no-cache-dir --only-binary=:all: numpy==2.2.6 matplotlib==3.10.8
FROM julia:1.12-bookworm@sha256:83c49705e6702c8a6e674be67d3c57e489a50df3e50997c84da49b5594808563
COPY --from=plotting /usr/local/ /usr/local/
ENV JULIA_NUM_THREADS=1 JULIA_NUM_PRECOMPILE_TASKS=1 JULIA_DEPOT_PATH=/opt/julia OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg LD_LIBRARY_PATH=/usr/local/lib
RUN julia --project=/opt/experiment -e 'using Pkg; Pkg.add(url="https://github.com/mauro3/WhereTheWaterFlows.jl", rev="5e7b95c0596caea3d042de04235496cf07176326"); using WhereTheWaterFlows'
COPY routing.jl report.py WATERFLOWS-LICENSE /app/
