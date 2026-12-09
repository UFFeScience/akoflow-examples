# Linear feedback and estimation with python-control

This benchmark asks three related questions. How much gain and phase
margin does a PID loop have? Can state feedback stabilize an upright
cart-pole near its equilibrium? How much can a Kalman predictor improve
a noisy position measurement?

1. Define the linear plant, control weights, and simulated noise parameters.
2. Run three independent activities. Compute the filtered-PID Bode margins
   and unit-step response, solve the cart-pole Riccati equation and
   simulate an initial tilt, and estimate a noisy double-integrator state.
3. Validate poles, covariance and errors, then render the trajectories.

The cart-pole model uses a point mass and linear dynamics near the upright
equilibrium. It does not model nonlinear swing-up, actuator saturation,
or a physical device. The Kalman result is the causal one-step prediction,
not a smoothed estimate that can see future measurements. Its RMSE
excludes the first 40 samples.

## Authors and reference

Sawyer Fuller, Ben Greiner, Jason Moore, Richard Murray, Rene van Paassen,
and Rory Yorke (2021),
[The Python Control Systems Library (python-control)](https://doi.org/10.1109/CDC45484.2021.9683368),
60th IEEE Conference on Decision and Control, 4875–4881.
This example adapts the CPU-only [python-control 0.10.2 API](https://python-control.readthedocs.io/en/0.10.2/)
with the SciPy backend. The library is BSD-3-Clause. Preserve its notices
if redistributing upstream code. All inputs and noise are synthetic.

## Run

Import v1 from the Hub and choose `community-docker-4slots` on the
installed Docker daemon. The three numerical analyses can run in
parallel. Evidence comes from one execution, without a separate
slot-equivalence test.

## Measured results

The PID phase margin was 73.95 degrees, with gain margin 21.63×. LQR moved the rightmost pole from 6.79 to -2.16, leaving a final tilt of 7.33e-11 rad. Kalman prediction reduced position RMSE by 82.5%. 10 of 10 scientific checks passed.

![Bode magnitude and phase and the closed-loop unit step](assets/pid.png)

Bode magnitude and phase and the closed-loop unit step.

![Open and closed cart-pole poles with trajectory after an initial tilt](assets/lqr.png)

Open and closed cart-pole poles with trajectory after an initial tilt.

![True position, noisy sensor and causal Kalman predictor](assets/kalman.png)

True position, noisy sensor and causal Kalman predictor.
