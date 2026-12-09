FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS plotting
RUN pip install --no-cache-dir --only-binary=:all: numpy==2.2.6 matplotlib==3.10.8
FROM julia:1.10-bookworm@sha256:080101c0b4358fcd4b29edf16daaea793ce062c564add424dac4a029c785c885
COPY --from=plotting /usr/local/ /usr/local/
ENV JULIA_NUM_THREADS=1 JULIA_NUM_PRECOMPILE_TASKS=1 JULIA_DEPOT_PATH=/opt/julia OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg LD_LIBRARY_PATH=/usr/local/lib
RUN julia --project=/opt/experiment -e 'using Pkg; Pkg.add(url="https://github.com/zmoitier/HAdaptiveIntegration.jl", rev="a3eb3aea6a4f347b2f8d442b0052e3967e7be53f"); using HAdaptiveIntegration'
COPY benchmark.jl report.py HADAPTIVE-LICENSE /app/
