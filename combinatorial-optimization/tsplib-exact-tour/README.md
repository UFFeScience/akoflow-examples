# TSPLIB exact-tour audit

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-75-tsplib-exact-tour?version=1) · `akoflow://hub/publications/7cd7926d-6206-44bc-b625-3b17bf1f2c58/versions/1`

![Three exact TSPLIB tour costs](./tsplib-optima.png)

Three compact symmetric traveling-salesperson instances exercise TSPLIB's
`ATT`, `EUC_2D`, and `EXPLICIT/LOWER_DIAG_ROW` distance encodings. The workflow
fetches each original archive at run time, verifies its pinned SHA-256, prepares
the integer distance matrix, and solves each instance independently with
SciPy's `milp` interface to HiGHS. A subtour-elimination loop adds valid cuts
until the selected edges form one Hamiltonian cycle. The final tour cost is
recomputed from the independently parsed matrix and compared with both the
solver's objective/bound and the published integer optimum.

| Instance | Dimension | Encoding | Published optimum | Archive SHA-256 |
| --- | ---: | --- | ---: | --- |
| att48 | 48 | ATT pseudo-Euclidean | 10,628 | `e09da8f5f976a755d5ac95dbc6b5c7e9f5e633813c944a0fe3c9e7b04bee268a` |
| berlin52 | 52 | EUC_2D | 7,542 | `5bd7da24ec487b0d0bab1d68c423310297865d0770b31e79e6c99ef7b264b832` |
| gr48 | 48 | EXPLICIT / LOWER_DIAG_ROW | 5,046 | `86a9a93881d9f64e9fec2df1a047aac45a61a40b34916cb56f50c278a151d9de` |

Inputs come directly from the [official TSPLIB instance archive](https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/). The original compressed files are not copied into this repository or the build context. The acquisition activity records their checksums and creates canonical matrices for the three solver activities; outputs retain matrix hashes, tours, computed objectives, solver bounds and timing. The scientific source is Gerhard Reinelt, “TSPLIB—A Traveling Salesman Problem Library,” *ORSA Journal on Computing* 3(4), 1991, [doi:10.1287/ijoc.3.4.376](https://doi.org/10.1287/ijoc.3.4.376). Instance attribution follows the headers: Padberg/Rinaldi for att48 and Grötschel for berlin52 and gr48.

## Execution

The five-activity DAG downloads and normalizes the three inputs, solves the three
instances in independent branches, and aggregates the results. The two-slot plan
runs two solver branches concurrently; the one-slot plan provides the matched
reference. Network requests occur only in the acquisition activity. Solver and
aggregation commands use the pinned local matrix files and make no external
requests.

The image uses Python 3.12, NumPy 2.5.5, SciPy 1.18.1, and Matplotlib 3.11.2.
SciPy documents `milp` as a wrapper around HiGHS; the SciPy distribution is
BSD-3-Clause and HiGHS is MIT-licensed. This workflow is an exact-tour audit of
three small published instances, not a general benchmark of large TSP solvers.

Execution v2 removes the image entrypoint so AkôFlow can supply the activity command. The first v1 launch failed before acquisition because the image entrypoint duplicated the activity command; that attempt is preserved in `evidence/failed-one-slot-v1.json`. The successful one-slot run `community-tsplib-one-slot-v2` completed all five activities in 46.83 s (17.60 compute seconds). All three tours matched the published integer optima and solver bounds: att48 10,628; berlin52 7,542; gr48 5,046, each with zero gap and a verified single Hamiltonian cycle. The daemon recorded one sampled CPU/memory observation per activity (memory peaks 12.6–53.7 MB; the single-sample CPU counters are zero and do not resolve short-task CPU usage). Hub v1 records the five completed activities, outputs, events, logs, and its available metrics summary. Full run evidence, per-activity series, and the Hub receipt are in `evidence/`. Anonymous import on a clean installation remains pending.
