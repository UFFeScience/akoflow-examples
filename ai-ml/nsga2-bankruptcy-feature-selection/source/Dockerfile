FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "numpy==1.26.4" "pandas==2.2.3" "scikit-learn==1.5.2" "matplotlib==3.8.4"
RUN pip install --no-cache-dir "lightgbm==4.5.0" "pymoo==0.6.1.3" "Boruta==0.4.3" "shap==0.46.0"
WORKDIR /app
RUN python -c "import hashlib,urllib.request;u='https://raw.githubusercontent.com/e-reis/bracis2026/07069b9dd816d99fb95f8d655c496d5b72e618a9/data.csv';d=urllib.request.urlopen(u,timeout=120).read();h=hashlib.sha256(d).hexdigest();assert h=='67bf2e7c75490f7ad3f76bbce57d49cdc25967cdab607527b94f944863fa14d8',h;open('/app/data.csv','wb').write(d)"
COPY study.py ./
