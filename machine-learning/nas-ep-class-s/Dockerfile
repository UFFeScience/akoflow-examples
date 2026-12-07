FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
WORKDIR /app
COPY workflow.py /app/workflow.py
COPY source/NPB3.4.4.tar.gz /app/source/NPB3.4.4.tar.gz
COPY bin/npb-ep /app/bin/npb-ep
RUN chmod 755 /app/bin/npb-ep
COPY bin/libgfortran.so.5.0.0 /usr/lib/x86_64-linux-gnu/libgfortran.so.5.0.0
RUN ln -s libgfortran.so.5.0.0 /usr/lib/x86_64-linux-gnu/libgfortran.so.5
COPY bin/libgomp.so.1.0.0 /usr/lib/x86_64-linux-gnu/libgomp.so.1.0.0
RUN ln -s libgomp.so.1.0.0 /usr/lib/x86_64-linux-gnu/libgomp.so.1
COPY bin/libquadmath.so.0.0.0 /usr/lib/x86_64-linux-gnu/libquadmath.so.0.0.0
RUN ln -s libquadmath.so.0.0.0 /usr/lib/x86_64-linux-gnu/libquadmath.so.0
ENV PYTHONDONTWRITEBYTECODE=1
