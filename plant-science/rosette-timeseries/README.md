# Tracking overlapping plant rosettes across a time series

In a top-view photograph, leaves from neighboring rosettes can touch or overlap. This workflow propagates plant labels through 54 photographs using the foreground masks supplied by the PlantCV tutorial. The archived frames are 820 × 616 pixels and span 9 December 2020 at 10:05 through 12 December 2020 at 18:05. The labels support a per-plant projected area series and a color overlay that shows how the plants change between frames.

![First photograph in the PlantCV reference sequence](assets/tray.png)

The first input frame shows the tray before applying the colored labels.

## Authors, references, and licenses

- Haley Schuhl, Keely E. Brown, Hudanyun Sheng, Parag K. Bhatt, Jorge Gutierrez, and colleagues, “PlantCV v4: Image analysis software for high-throughput plant phenotyping,” *The Plant Phenome Journal* (2026), e70065. [DOI: 10.1002/ppj2.70065](https://doi.org/10.1002/ppj2.70065)
- Malia A. Gehan, Noah Fahlgren, Argelia Lorence, and colleagues, “PlantCV v2: Image analysis software for high-throughput plant phenotyping,” *PeerJ* 5 (2017), e4088. [DOI: 10.7717/peerj.4088](https://doi.org/10.7717/peerj.4088)
- The Donald Danforth Plant Science Center's [PlantCV image-series tutorial](https://github.com/danforthcenter/plantcv-tutorial-segment-image-series/tree/e1f7d098bc46b60035c9100e986ae1c0fb19b1d6) supplies the RGB images, binary masks and seed regions. The tutorial data are CC BY 4.0 and the upstream notice is in `DATA-LICENSE.txt`. PlantCV 4.11.3 is MPL 2.0.

## Activities

1. Associate each original photograph with the supplied foreground mask by timestamp. Preserve the original intervals for area measurements.
2. Run PlantCV's watershed label propagation with the tutorial seed regions and a three-frame window. This step processes the 54 frames in order.
3. Measure each label's projected area in pixels per frame.
4. Render a consistent color overlay and an animated GIF. The animation uses one display duration per source frame. Steps 3 and 4 can run concurrently after the segmentation.

The labels depend on the supplied masks and seed positions. Projected area is an image measurement. This release covers the RGB time-series example. Chlorophyll fluorescence and multispectral measurements are outside this run.

Generate the portable definition with `python3 scripts/create_workflow.py > workflow.json` and import it in AkôFlow using a local Docker runtime named `community-docker-local`.

## Measured result

Run `rosettes-four-slot-v2` completed all four activities. PlantCV processed 54 timestamped frames. The resulting table has 648 label–frame area entries, with 6 labels observed at least once.

![Color-coded rosette labels across all 54 frames](assets/rosettes.gif)

Each color represents a propagated label. The GIF uses uniform playback intervals even when the input timestamps are irregular.

![Color overlay from the final frame](assets/final-overlay.png)
