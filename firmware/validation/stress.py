"""Freeze the estimator and look for failures off the nominal noise and velocity assumptions."""

import numpy as np

import scenarios as s

s.rng = np.random.default_rng(650773)
steps = []
for noise in [1, 2, 4]:
    for mass in [0.1, -0.1, 10, -10]:
        for k in range(250):
            buffers = []
            t, r = s.run(s.plus(mass), noise=noise, jitter=250, buffers=buffers)
            first = s.reach(t, r[:, 0] * np.sign(mass), 0.9 * abs(mass))
            if not np.isfinite(first):
                name = f"failure_{noise}x_{mass}g_{k}"
                s.trace(name, t, r)
                s.save(name + "_codes", "t_us ch code", sorted(buffers))
            end = r[t > 0.85, 0]
            steps.append(
                [
                    noise,
                    mass,
                    k,
                    round(1000 * first, 3),
                    int(abs(end[-1] - mass) > 0.00001),
                    int(max(abs(end - mass)) > 0.100001),
                    int((r[:, 5] == 1).any()),
                ]
            )
s.save(
    "stress_trials",
    "noise step_g id t90_ms wrong_digit_at_end outside_01_after850 false_brew",
    steps,
)
totals = []
for noise in [1, 2, 4]:
    for mass in [0.1, -0.1, 10, -10]:
        v = np.array([row[3:] for row in steps if row[:2] == [noise, mass]])
        totals.append(
            [
                noise,
                mass,
                len(v),
                *s.quant(v[:, 0]),
                int(np.isinf(v[:, 0]).sum()),
                *v[:, 1:].sum(axis=0).astype(int),
            ]
        )
s.save(
    "stress",
    "noise step_g n median_ms p95_ms misses end_mismatch not_settled false_brew",
    totals,
)
control = []
for m, duration in [(15, 0.10), (20, 0.25), (450, 0.08), (500, 0.25), (10, 0.05)]:

    def placement(t, h, m=m, duration=duration):
        if m == 10:
            return m * (s.response(t, h) - s.response(t - duration, h)), 0
        return m * (
            s.response(t, h, True) - s.response(t - duration, h, True)
        ) / duration, 0

    for k in range(150):
        t, r = s.run(placement, duration=3.2)
        control.append([m, duration, k, int((r[:, 5] == 1).any()), r[-1, 0]])
s.save("placement", "mass_g seconds id false_brew end_g", control)
print(
    "noise and movement trials",
    len(steps),
    "placements and taps",
    len(control),
    "accidental brews",
    sum(x[3] for x in control),
)
