FROM python:3.10-slim-bookworm@sha256:5be5aaecb962a41567bc8041f1e9e3432cb085b037fe057f9a562630b2e4b370
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TORCH_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl MNE_DATA=/tmp/mne_data MOABB_RESULTS=/tmp/moabb GIT_PYTHON_REFRESH=quiet
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple torch==2.4.1 \
 && pip install --no-cache-dir moabb==1.1.1 braindecode==0.7 foolbox==3.3.4 scikit-learn==1.5.2 matplotlib==3.8.4 numpy==1.26.4 scipy==1.11.4 pandas==1.5.3
RUN mkdir -p /tmp/mne_data /tmp/mpl && python -c "import mne; mne.set_config('MNE_DATA','/tmp/mne_data',set_env=False)" || true
WORKDIR /app
COPY study.py ./
