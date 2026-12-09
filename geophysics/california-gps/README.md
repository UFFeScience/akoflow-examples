# California GPS crustal velocity and spatial validation

The GPS data contain east, north and vertical velocity estimates from 2,458 geodetic stations. The workflow maps all three components in millimetres per year and compares model scores when validation stations are selected randomly or separated by geographic blocks. Nearby stations can provide similar observations, so random validation can make interpolation look more reliable than prediction in a withheld region.

![Observed vertical station velocity across California](assets/stations.png)

Each dot represents an input GPS station, colored by measured vertical velocity. This is the observed field before gridding.

## Authors, references, and licenses

- Leonardo Uieda, “Verde: Processing and gridding spatial data using Green's functions,” *Journal of Open Source Software* 3(30) (2018), 957. The workflow uses Verde 1.9.0 under BSD-3-Clause for block means, splines and spatial folds. [DOI: 10.21105/joss.00957](https://doi.org/10.21105/joss.00957)
- David R. Roberts and colleagues, “Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure,” *Ecography* 40(8) (2017), 913–929. [DOI: 10.1111/ecog.02881](https://doi.org/10.1111/ecog.02881)
- The [California GPS benchmark distributed by Verde](https://github.com/fatiando/verde/blob/db3cdf21ef1bd1d66dab803f9bbb2650314e33f7/data/california-gps.csv.xz) comes from the EarthScope Plate Boundary Observatory / UNAVCO GAGE Facility (NSF EAR-1261833). Velocities are in the NAM08 frame.

## Workflow

1. Load all 2,458 stations and check finite velocity estimates and positive uncertainties. Project coordinates into Mercator metres and render the observed vertical field.
2. Compare four spline damping values in independent branches. Each branch uses five folds under three schemes: shuffled random, balanced 55.5 km spatial blocks, and unbalanced blocks. Apply inverse-variance weights and uncertainty-aware 9.25 km block means to the training data of each fold.
3. Select damping independently for each component using its balanced spatial validation mean R². Fit each component to the full dataset and publish the predicted grids within the station convex hull.

Generate the definition with `python3 scripts/create_workflow.py > workflow.json` and import it into AkôFlow with the `community-docker-local` runtime. The image recipe fetches the fixed upstream data revision and installs the Verde dependencies.

## Measured result

All six activities completed in run `gps-four-slot-v3`. The table shows mean held-out R² at the damping selected independently for each component by balanced block validation.

| Component | Damping | Random | Balanced blocks | Unbalanced blocks |
| --- | ---: | ---: | ---: | ---: |
| east | 1e-10 | 0.980 | 0.929 | 0.942 |
| north | 1e-10 | 0.979 | 0.925 | 0.934 |
| up | 1e-08 | 0.461 | 0.044 | 0.005 |

![Predicted east, north, and vertical crustal velocity](assets/velocity-maps.png)

The maps show interpolation inside the convex hull of the station network. Each panel uses its own symmetric color scale. The fixed projected block sizes and these cross-validation scores describe this adaptation, not an independent test set or an exact reproduction of a published benchmark.
