# Discrete-event queueing benchmarks with SimPy

This workflow tests three questions: how quickly queues grow as servers approach capacity, whether simulated occupancy agrees with the mean arrival rate and sojourn time, and how non-preemptive priority redistributes waiting between urgent and standard jobs.

## Authors and references

Norm Matloff (2008), *Introduction to Discrete-Event Simulation and the SimPy Language*, University of California, Davis. [Instructional reference](https://heather.cs.ucdavis.edu/~matloff/156/PLN/DESimIntro.pdf).

John D. C. Little (1961), “A Proof for the Queuing Formula: L = λW,” *Operations Research* 9(3), 383–387. [DOI 10.1287/opre.9.3.383](https://doi.org/10.1287/opre.9.3.383). The implementation uses [SimPy 4.1.2](https://pypi.org/project/simpy/4.1.2/) under the MIT license. Credit for SimPy goes to its team and original creators Klaus Müller and Tony Vignaux. [Project source](https://gitlab.com/team-simpy/simpy/).

## Workflow and inputs

1. Set up deterministic scenarios with Poisson arrivals, exponential service, 20 independent replications, and base seed 2026. No observed arrival or service data are used.
2. Run five independent simulation activities. Three M/M/3 activities use utilization 0.50, 0.75 and 0.90. A two-station tandem compares its mean sojourn time and occupancy to analytical references. A paired two-server experiment gives 25% of customers urgent priority and compares each policy on the same inputs.
3. Aggregate the results and plot the comparison. Mean wait and sojourn are calculated for arrivals in [2,000, 10,000), allowing those jobs to finish. Occupancy is integrated over that fixed window and includes jobs that arrived before warm-up and were still present. The small finite-window boundary difference is retained in the Little's Law residual.

Generate the definition with `python3 scripts/create_workflow.py > workflow.json` and open it in AkôFlow using the Docker runtime. There are seven activities and up to four can run concurrently in the tested schedule. No networking is needed at runtime.

## Measured results

Run `simpy-four-slot-v1` completed all seven activities. Error bars for M/M/3 waits and tandem sojourns are 95% t intervals calculated across independent replication means.

![Comparison of Erlang-C, tandem network and priority scheduling results](assets/queues.png)

| M/M/3 utilization | Erlang-C mean wait | Simulated mean wait | Relative error |
| --- | ---: | ---: | ---: |
| 50% | 0.1579 | 0.1591 | 0.78% |
| 75% | 0.7570 | 0.7375 | 2.58% |
| 90% | 2.7235 | 2.6988 | 0.91% |

The two-station tandem mean sojourn was **7.415**, versus the analytical **7.473**. Its occupancy-versus-arrival-rate-times-sojourn residual was **0.03%**.

Urgent mean wait changed from **1.863** under FIFO to **0.446** under priority. The standard-class wait changed from **1.854** to **2.330**. Overall mean wait changed from **1.857** to **1.862**. These values apply to the modeled arrival and service assumptions.

Proposed checks not met: none. No second scheduling profile was run.
