"""Synthetic hold-out. Drive compiled A5 firmware with 24-bit code streams; no ESP or graphics mock as timing evidence."""

import csv
import ctypes as C
import sys
from pathlib import Path

import numpy as np
from scipy.linalg import cholesky
from scipy.signal import lfilter
from scipy.stats import irwinhall

dst = Path(sys.argv[1]).resolve()
f = C.CDLL(str(dst / "replay.so")).replay
arr = np.ctypeslib.ndpointer(dtype=np.int32, flags="C_CONTIGUOUS")
f.argtypes = [
    arr,
    arr,
    C.c_int,
    arr,
    arr,
    C.c_int,
    arr,
    C.c_int,
    np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS"),
    C.c_int,
]
f.restype = C.c_int
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 98260301
rng = np.random.default_rng(seed)
# ADC noise: 48 nV input referred, plus 13 nV Johnson RMS. Normalized sinc4 autocovariance.
cov = irwinhall(8).pdf(4 + np.arange(4))
c = cholesky(
    np.pad(cov / cov[0], (0, 60))[
        np.clip(abs(np.subtract.outer(np.arange(64), np.arange(64))), 0, 63)
    ],
    lower=True,
)[-1, -4:][::-1]
dt = 0.0165763
reject = 0
total = 0


def response(t, h, integrate=False):
    u = (t - 0.00027) / h
    x = np.clip(u, 0, 4)
    p = 5 if integrate else 4
    y = (
        x**p
        - 4 * np.maximum(0, x - 1) ** p
        + 6 * np.maximum(0, x - 2) ** p
        - 4 * np.maximum(0, x - 3) ** p
    ) / (120 if integrate else 24)
    if integrate:
        y = h * np.where(u > 4, u - 2, y)
    return y


def run(
    signal,
    duration=1.1,
    rate=None,
    jitter=40,
    noise=1.0,
    tare=-0.53,
    base=(302.04, 412.01),
    drop=False,
    buffers=None,
):
    global reject, total
    if rate is None:
        rate = rng.uniform(78, 82.4, 2)
    streams = []
    for k, hz in enumerate(rate):
        h = 1 / hz
        t = np.arange(-2.8 + rng.random() * h, duration + h, h)
        a, b = signal(t, h)
        raw = (
            10240 + (base[0] + a) * 1424 + (base[1] + b) * 15
            if k == 0
            else -19000 - (base[0] + a) * 23 - (base[1] + b) * 1437
        )
        raw = raw + noise * 32.4 * lfilter(c, [1.0], rng.normal(size=len(t)))
        us = np.rint(t * 1e6 + rng.uniform(0, jitter, len(t))).astype(np.int32)
        if drop and k == 1:
            w = ~((t > 1.7) & (t < 1.8))
            us = us[w]
            raw = raw[w]
        codes = np.rint(raw).astype(np.int32)
        streams.extend([us, codes, len(us)])
        if buffers is not None:
            buffers.extend(zip(us, [k] * len(us), codes, strict=True))
    stamp = np.rint(np.arange(-2.8 + rng.random() * dt, duration, dt) * 1e6).astype(
        np.int32
    )
    res = np.empty((len(stamp), 12))
    bad = f(*streams, stamp, len(stamp), res, round(tare * 1e6))
    if not drop:
        total += 1
        reject += bad
        if bad or res[stamp > -1000000, 6].any():
            raise ValueError("unexpected missing data")
        if res[:, 11].sum() != 1:
            raise ValueError("tare failed")
    return stamp / 1e6, res


def save(name, header, rows):
    with (dst / (name + ".csv")).open("w", newline="") as fp:
        w = csv.writer(fp)
        w.writerow(header.split())
        w.writerows(rows)


def quant(x):
    return np.round(np.percentile(x, [50, 95], method="inverted_cdf"), 6).tolist()


def reach(t, v, lower):
    use = t >= 0
    good = (v >= lower - 1e-6) & use
    return t[good][0] if good.any() else np.inf


def trace(name, t, r):
    save(
        name,
        "seconds displayed_g block10_g continuous_net_g gross10_g out_gps state missing interrupted beverage_g water_g onset_s tare",
        np.round(np.column_stack([t, r]), 6),
    )


def plus(m):
    return lambda t, h: (m * response(t, h), 0)


def waterfall(v, until, drip=0):
    def signal(t, h):
        start = response(t, h, True)
        poured = v * (start - response(t - until, h, True))
        cup = drip * (response(t - 0.55, h, True) - response(t - until - 0.55, h, True))
        return poured - cup, cup

    return signal


def main():
    changes = []
    times = []
    for m in (0.1, 0.2, 1, 10, 100):
        for i in range(2000):
            t, r = run(plus(m))
            if i == 97:
                trace(f"step_{m}", t, r)
            if i == 631 and m == 0.1:
                trace("rerun_631", t, r)
            if i == 277 and m == 0.2:
                trace("rerun_277", t, r)
            for j, key in enumerate(("live", "block10")):
                first = reach(t, r[:, j], 0.9 * m)
                valid = (abs(r[t > 0.85, j] - m) < 0.100001).all()
                times.append(
                    (
                        m,
                        i,
                        key,
                        round(first * 1000, 3),
                        int(valid),
                        round(r[-1, j], 4),
                        int((r[:, 5] == 1).any()),
                    )
                )
        for key in ("live", "block10"):
            subset = [x for x in times if x[0] == m and x[2] == key]
            v = [x[3] for x in subset]
            changes.append(
                [
                    m,
                    key,
                    len(v),
                    *quant(v),
                    int(sum(np.isinf(v))),
                    sum(1 - x[4] for x in subset),
                    sum(x[6] for x in subset),
                ]
            )
    save(
        "latency",
        "step_g path n p50_ms p95_ms missed not_within_01_after_850ms false_start",
        changes,
    )
    save(
        "latency_trials",
        "step_g trial path first_digit90_ms stable_within_01 last_digit_g brew",
        times,
    )
    flows = []
    all_flows = []
    for v in (1, 3, 5, 10, 20, 30):
        stop = 3.0
        for i in range(300):
            t, r = run(waterfall(v, stop, min(8, v * 0.6)), duration=4.6)
            if i == 80:
                trace(f"pour_{v}", t, r)
            pouring = (t > 1.9) & (t < 2.94)
            ready = t >= stop
            a = r[:, 5] == 1
            for j, key in enumerate(("live", "block10")):
                lag = v * t[pouring] - r[pouring, j]
                errors = abs(r[ready, j] - v * stop)
                held = np.maximum.accumulate(errors[::-1])[::-1] <= 0.1000001
                delay = t[ready][held][0] - stop if held.any() else np.inf
                all_flows.append(
                    [
                        v,
                        i,
                        key,
                        np.median(lag),
                        1000 * delay,
                        int(a.any()),
                        t[a][0] if a.any() else np.inf,
                        r[-1, j] - v * stop,
                        r[-1, 10],
                    ]
                )
        for key in ("live", "block10"):
            sub = np.array([x[3:] for x in all_flows if x[0] == v and x[2] == key])
            flows.append(
                [
                    v,
                    key,
                    len(sub),
                    *quant(sub[:, 0]),
                    *quant(sub[:, 1]),
                    int(sum(np.isinf(sub[:, 1]))),
                    int(sum(sub[:, 2])),
                    *quant(sub[:, 3] * 1000),
                    *quant(abs(sub[:, 4])),
                ]
            )
    save(
        "pour_trials",
        "gps trial path lag_g stop_ms started switch_s final_error_g onset_s",
        all_flows,
    )
    save(
        "pour",
        "gps path n lag50_g lag95_g stop50_ms stop95_ms missed starts start50_ms start95_ms abs_end50_g abs_end95_g",
        flows,
    )
    still = []
    for m in [0, 0.05, 20, 100, 500, 1000]:
        values = []
        for i in range(30):
            t, r = run(plus(m), duration=61.1)
            if i == 0 and m == 20:
                trace("still20", t, r)
            w = t > 1.1
            z = r[w, 2] - m
            values.append(
                [
                    np.std(z),
                    np.mean(z),
                    np.max(abs(z)),
                    (np.diff(r[w, 0]) != 0).sum(),
                    int((r[:, 5] == 1).any()),
                ]
            )
        v = np.array(values)
        still.append(
            [
                m,
                len(v),
                *quant(v[:, 0]),
                round(max(abs(v[:, 1])), 6),
                round(max(v[:, 2]), 6),
                *quant(v[:, 3]),
                int(sum(v[:, 4])),
            ]
        )
    save(
        "still",
        "g trials sd50_g sd95_g max_abs_mean_g max_abs_point_g flicker50 flicker95 false_start",
        still,
    )
    transfer = []
    for pair in [(78, 82.4), (82.4, 78), (80, 80), (80, 80.08)]:
        for level in (0, 1):
            for k in range(16):
                t, v = run(
                    waterfall(0, 8, 20), duration=10, rate=pair, jitter=40, noise=level
                )
                # The vessel gains exactly what the filter loses; no new water.
                err = v[t > 0, 2]
                transfer.append(
                    [
                        *pair,
                        level,
                        k,
                        np.max(abs(err)),
                        np.mean(err),
                        int((v[:, 5] == 1).any()),
                        np.max(abs(v[t > 0, 0])),
                    ]
                )
    save(
        "transfer",
        "hz4 hz5 noise trial max_abs_g mean_g false_brew max_display_abs_g",
        transfer,
    )
    t, r = run(waterfall(10, 3, 4), duration=4.5, drop=True)
    trace("disconnected", t, r)
    assert (
        np.all(r[t > 1.8, 6]) and np.all(r[t > 1.8, 7]) and np.all(r[t > 1.8, 5] == 1)
    )
    print("seed", seed, "clean trials", total, "unexpected rejects", reject)


if __name__ == "__main__":
    main()
