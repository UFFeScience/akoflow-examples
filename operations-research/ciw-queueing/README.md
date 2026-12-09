# Queueing theory benchmarks with Ciw

How closely does a discrete-event simulation match queueing theory?
This benchmark compares simulated waiting times, occupancy, throughput,
and rejected arrivals with analytical formulas on synthetic networks.

1. Prepare analytical references and a 20-replication seed schedule.
2. Run nine independent simulation activities. Six cover single- and
   three-server Erlang-C queues at three loads. The others check an open,
   three-node Jackson network, a finite-capacity M/M/1/K system, and a
   two-class non-preemptive priority queue.
3. Aggregate errors and report which targets passed. Render the
   waiting-time curves with 95% replication intervals, the Jackson
   node comparisons, and the blocking and priority plots.

The observation window is time 200–2200. We keep running for a guard
interval so records for in-window arrivals can finish service. Occupancy
and utilization integrate records clipped to the observation window.
For M/M/1/5, four places are available to wait and one is in service.
These are finite Monte Carlo estimates and should not be read as
measurements of a real service system.

## Authors and references

Geraint I. Palmer, Vincent A. Knight, Paul R. Harper, and Asyl L. Hawa,
[Ciw: An open-source discrete event simulation library](https://doi.org/10.1080/17477778.2018.1473909),
*Journal of Simulation*, 13(1), 68–82, published online in 2018.
This example uses [Ciw 3.2.7](https://pypi.org/project/ciw/3.2.7/) under
the MIT license. Preserve the upstream notice when redistributing the
package. Arrivals, services, and routes are simulated locally and require
no external datasets.

## Run

Import v1 from the Hub and select the installed Docker environment with
`community-docker-4slots`. Up to four independent scenarios can run at a
time. The evidence is from one execution, without a separate
slot-equivalence replay.

## Measured results

Maximum Erlang-C wait error was 11.39%. Jackson throughput error was at most 0.81%. M/M/1/5 blocking error at 0.8 load was 0.25 percentage points. High-priority customers waited 21.0% as long on average as low-priority customers. 6 of 8 scientific checks passed. Checks outside target: erlang_wait, jackson_wait.

![Erlang-C waiting times and simulation replication intervals](assets/erlang.png)

Erlang-C waiting times and simulation replication intervals.

![Analytical and simulated metrics for the three Jackson nodes](assets/jackson.png)

Analytical and simulated metrics for the three Jackson nodes.

![Finite-capacity blocking and priority waiting distributions](assets/blocking-priority.png)

Finite-capacity blocking and priority waiting distributions.
