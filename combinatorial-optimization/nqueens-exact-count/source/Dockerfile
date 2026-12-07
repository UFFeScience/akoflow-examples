FROM alpine@sha256:69447917796609cfd4bc55d0e4989e311549510ca3c5ee4eb768e25dce5f78bc AS build
RUN apk add --no-cache build-base
WORKDIR /src
COPY solver.c .
COPY manifests/ /input/
RUN cc -O2 -std=c11 -D_POSIX_C_SOURCE=200809L -static -s solver.c -o /nqueens

FROM scratch
COPY --from=build /nqueens /nqueens
COPY solver.c /source/solver.c
COPY manifests/ /input/
