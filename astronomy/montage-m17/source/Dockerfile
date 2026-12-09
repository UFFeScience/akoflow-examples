FROM ovvesley/akoflow-wf-montage@sha256:26b060b83b990557ea86ab40503cc8f17ab6016b5973e7e6f9201100a96440c9
COPY region.hdr mosaic.sh /m17/
ADD https://irsa.ipac.caltech.edu/ibe/data/twomass/allsky/allsky/990502s/s135/image/ji1350080.fits.gz /m17/frames/ji1350080.fits.gz
ADD https://irsa.ipac.caltech.edu/ibe/data/twomass/allsky/allsky/990502s/s142/image/ji1420186.fits.gz /m17/frames/ji1420186.fits.gz
ADD https://irsa.ipac.caltech.edu/ibe/data/twomass/allsky/allsky/990502s/s142/image/ji1420198.fits.gz /m17/frames/ji1420198.fits.gz
RUN for input in /m17/frames/*.fits.gz; do gzip -d "$input" || exit; done
