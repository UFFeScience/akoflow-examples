# Montage mosaic of M17 in the 2MASS J band

This smoke workflow builds an astronomical mosaic around RA 275.1°, Dec −16.17° from three public 2MASS All-Sky Atlas images. The target grid is 288 × 288 pixels with a TAN projection and one arcsecond per pixel.

## Scientific purpose and credits

M17, the Omega Nebula, is a star-forming region. This workflow combines overlapping near-infrared exposures into one image on a common sky grid. Splitting reprojection by input frame lets AkôFlow schedule independent work before mosaicking.

- **Workflow reference.** Gurmeet Singh, Karan Vahi, Arun Ramakrishnan, Gaurang Mehta, Ewa Deelman and coauthors used M17 as a Montage workload in [*Optimizing Workflow Data Footprint* (2007)](https://dcc.ligo.org/public/0006/P070017/000/P070017-00.pdf). The AkôFlow example adapts the reprojection and coadd stages to a three-frame cutout.
- **Mosaicking software.** G. Bruce Berriman, John Good, Anastasia C. Laity and coauthors describe the toolkit and its parallel execution model in [*Montage: a Grid Portal and Software Toolkit for Science-Grade Astronomical Image Mosaicking*](https://arxiv.org/abs/1005.4454).
- **Observations.** Michael F. Skrutskie, Roc M. Cutri, Robert Stiening and coauthors describe the survey in [*The Two Micron All Sky Survey (2MASS)* (2006)](https://doi.org/10.1086/498708).

The [2MASS survey](https://irsa.ipac.caltech.edu/Missions/2mass.html) was a joint project of the University of Massachusetts and the Infrared Processing and Analysis Center at Caltech, funded by NASA and the National Science Foundation. The input Atlas frames are distributed by NASA/IPAC IRSA. The manifest in `inputs/smoke-j.csv` lists the archive URLs. The target grid is in `source/region.hdr`.

The workflow uses [Montage](https://irsa.ipac.caltech.edu/Montage/docs/design.html) to reproject each frame with `mProject`, index the images with `mImgtbl`, combine the science and area images with `mAdd`, and render a grayscale preview with `mViewer`. The Dockerfile pins the Montage base image by digest and fetches the public archive inputs during the build.

The workflow runs three independent reprojections, one for each frame. Each writes a science FITS and an area FITS with a unique filename. The fourth activity waits for all three, then writes the combined science FITS, area FITS, and PNG preview. On an environment with two slots, the first two reprojections can run concurrently.

Run `python3 scripts/create_workflow.py > workflow.json` to generate the portable workflow definition. Import the definition in AkôFlow and assign the three reprojections to available local CPU slots before the mosaic activity.

This is the three-frame smoke case for [Community Explorer #94](https://github.com/UFFeScience/akoflow-community-explorer/issues/94). Overlap fits, global background corrections, and larger scaling measurements remain separate work.

## Published run

Import `akoflow://hub/publications/dd356bea-02c5-4db3-a00a-5b8ec10faf8d/versions/1` in AkôFlow. The [Hub result](https://hub.akoflow.com/o/akoflow/community-explorer-issue-94-montage-m17?version=1) records four completed activities and includes the FITS products, PNG, logs, events, and resource metrics collected by the daemon.

![Grayscale mosaic of M17 from 2MASS J-band images](assets/m17-j.png)

The preview was rendered by Montage from the coadd in run `m17-dag-one-slot-v1`, on the 288 × 288 target grid.

## Local parallel run

The one-slot run completed four activities and registered ten outputs in about 129 seconds, including cold image preparation. The two-slot run (`m17-dag-two-slot-v1`) also completed four activities and registered ten outputs, in about 41 seconds with the image already available. The two initial reprojections overlapped for 2.54 seconds. The mosaic began after all three reprojections finished. The different image preparation conditions prevent using these wall times as a speedup measurement.

![Timeline of the three reprojections and mosaic activity](assets/m17-timeline.png)

The timeline uses activity start and finish times from the two-slot run. The two upper reprojection bars overlap, and the mosaic starts once all reprojections finish. Gaps include work outside the measured activity intervals.
