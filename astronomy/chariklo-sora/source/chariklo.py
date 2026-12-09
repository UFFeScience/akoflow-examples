"""Project the SORA tutorial chords and estimate Chariklo's apparent limb."""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import least_squares

out = Path("outputs")
out.mkdir(exist_ok=True)
site_keys = ("out", "ond", "tiv", "whc", "whc", "hak")
curve_keys = ("out_lc", "ond_lc", "tiv_lc", "whc_c14_lc", "whc_d16_lc", "hak_lc")
offsets = (-0.150, -0.190, -0.150, -0.375, 0.0, 0.0)


def save(name, value):
    (out / name).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def project():
    from astropy.utils import iers
    from sora import Body, LightCurve, Observer, Occultation, Star

    iers.conf.auto_download = False
    obs = json.loads(Path("/app/observations.json").read_text())
    bsp = Path("/data/SORA_guidelines/input/bsp")
    body = Body(name="Chariklo", spkid="2010199", database=None,
                ephem=[str(bsp / name) for name in ("Chariklo.bsp", "de438_small.bsp")])
    star = Star(coord="18 55 15.65250 -31 31 21.67051", local=True, nomad=False)
    event = Occultation(star=star, body=body, time="2017-06-22 21:18")
    positive, negative = [], None
    for site, key, dt in zip(site_keys, curve_keys, offsets):
        observer = Observer(**obs["observers"][site])
        curve = LightCurve(**obs["lightcurves"][key])
        curve.dt = dt
        name = curve.name.removesuffix(" lc")
        event.chords.add_chord(name=name, observer=observer, lightcurve=curve)
        chord = event.chords[name]
        if key == "hak_lc":
            f, g = chord.path(segment="negative", step=1)
            negative = np.column_stack((f, g)).tolist()
            continue
        endpoints = []
        for phase in ("immersion", "emersion"):
            f, g, vf, vg = chord.get_fg(time=phase, vel=True)
            err = getattr(curve, phase + "_err")
            endpoints.append([float(f), float(g), max(float(np.hypot(vf, vg) * err), 0.01)])
        positive.append({"name": name, "endpoints": endpoints})
    if len(positive) != 5 or not negative:
        raise ValueError("Expected five positive chords and the Hakos non-detection")
    save("chords.json", {"positive": positive, "negative": negative})


def scaled_radius(xy, params):
    f, g, a, flattening, theta = params
    x, y = (xy - [f, g]).T
    major = x * np.cos(theta) + y * np.sin(theta)
    minor = -x * np.sin(theta) + y * np.cos(theta)
    return np.hypot(major, minor / (1 - flattening)) / a


def fit(shard):
    data = json.loads((out / "chords.json").read_text())
    contacts = np.array([point for chord in data["positive"] for point in chord["endpoints"]])
    negative = np.array(data["negative"])
    negative = negative[np.linalg.norm(negative, axis=1) <= 400]

    def residual(params):
        a = params[2]
        contacts_error = (scaled_radius(contacts[:, :2], params) - 1) * a / contacts[:, 2]
        intrusion = max(0.0, 1 - scaled_radius(negative, params).min())
        return np.r_[contacts_error, 10 * a * intrusion]

    rng = np.random.default_rng(8070 + shard)
    trials = []
    for _ in range(12):
        initial = [-15 + rng.uniform(-8, 8), -2.5 + rng.uniform(-15, 15),
                   rng.uniform(105, 165), rng.uniform(0.01, 0.3), rng.uniform(-np.pi, np.pi)]
        fit_result = least_squares(residual, initial,
                                   bounds=([-80, -80, 85, 0, -4*np.pi],
                                           [80, 80, 200, 0.65, 4*np.pi]))
        if fit_result.success:
            trials.append((float(2 * fit_result.cost), fit_result.x.tolist()))
    score, params = min(trials)
    save(f"fit-{shard}.json", {"score": score, "parameters": params, "converged": len(trials)})


def render():
    data = json.loads((out / "chords.json").read_text())
    trials = [json.loads((out / f"fit-{i}.json").read_text()) for i in range(4)]
    best = min(trials, key=lambda row: row["score"])
    f, g, a, flattening, theta = best["parameters"]
    phase = np.linspace(0, 2*np.pi, 360)
    x, y = a*np.cos(phase), a*(1-flattening)*np.sin(phase)
    fig, ax = plt.subplots(figsize=(9, 7))
    ax.plot(f+x*np.cos(theta)-y*np.sin(theta), g+x*np.sin(theta)+y*np.cos(theta),
            color="black", lw=2, label="Fitted limb")
    for chord in data["positive"]:
        xy = np.asarray(chord["endpoints"])
        ax.plot(xy[:, 0], xy[:, 1], "o-", label=chord["name"])
    ax.plot(*np.asarray(data["negative"]).T, "--", color="gray", label="Hakos non-detection")
    ax.set(xlabel="East (km)", ylabel="North (km)", title="Chariklo · 22 June 2017",
           xlim=(210, -250), ylim=(-240, 210), aspect="equal")
    ax.legend(loc="upper left", fontsize=8)
    fig.savefig(out / "chariklo-limb.png", dpi=140, bbox_inches="tight")
    save("summary.json", {"center_east_km": f, "center_north_km": g,
                          "semimajor_km": a, "flattening": flattening,
                          "position_angle_deg_east_of_north": (90-np.degrees(theta)) % 180,
                          "score": best["score"], "starts_converged": sum(t["converged"] for t in trials)})


mode = sys.argv[1]
if mode == "project":
    project()
elif mode == "fit":
    fit(int(sys.argv[2]))
elif mode == "render":
    render()
else:
    raise ValueError(f"Unknown mode: {mode}")
