# Sioux Falls and Anaheim traffic equilibrium replay

Hub v1: [public workflow and run](https://hub.akoflow.com/o/akoflow/community-explorer-issue-79-tntp-equilibrium?version=1) · `akoflow://hub/publications/5ef4f914-2ecd-4515-a068-30f5adfd032d/versions/1`

![Frank–Wolfe relative equilibrium gaps](./equilibrium-convergence.png)

This four-activity AkôFlow workflow downloads the Sioux Falls and Anaheim TNTP
network, demand, and archived flow files at runtime from pinned upstream commit
`d1639b4ef218c17928ba573e806ddf8ba5e7ae6d`, verifies SHA-256, and solves each
network independently using Frank–Wolfe with BPR link costs. The final activity
aggregates equilibrium gaps, Beckmann objectives, link-flow errors, and a
convergence plot. The downloaded inputs are not bundled in the image or source
repository.

The upstream repository describes its datasets as donated for academic research
and requests source attribution. See its [README and terms](./upstream-README.txt)
and cite the [Transportation Networks for Research](https://github.com/bstabler/TransportationNetworks)
repository. Network and OD provenance follows LeBlanc, Morlok, and Pierskalla
(1975), “An efficient approach to solving the road network equilibrium traffic
assignment problem,” *Transportation Research* 9, 309–318.

## Completed reference execution

`community-tntp-one-slot-v3` completed all four AkôFlow activities in 251.14 s.
This is a completed diagnostic run; it did **not** pass the scientific acceptance
checks. Sioux Falls stopped at 1,200 iterations with relative gap
`9.36e-5`, above the `1e-5` target. Anaheim reached gap `9.65e-6`, but its
Beckmann objective differed from the archived reference by 6.25%. The Sioux
Falls objective comparison also exposed inconsistent units in the supplied
reference value (the workflow integrates raw TNTP input units, while the
metadata reports a scaled figure).

The current solver also needs the Anaheim centroid rule enforced: nodes below
first-through node 39 must not be used as intermediate shortest-path nodes,
while remaining valid OD endpoints. Until that is corrected and both cases pass
the declared criteria, the results are provisional and the issue remains open.
The exact per-link outputs, convergence histories, summary, run record, and
per-activity metrics are in [`evidence/`](./evidence/).
