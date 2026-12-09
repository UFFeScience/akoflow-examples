"""Offline timescale and historical LEO propagation benchmark."""
import csv
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
from skyfield.api import EarthSatellite, load, wgs84
from skyfield.timelib import julian_date

OUT=Path("outputs")
OUT.mkdir(exist_ok=True)
SATELLITES=("iss","terra","noaa19")
BANDS=dict(iss=(380,460),terra=(670,740),noaa19=(820,890))
STATIONS={"Rio de Janeiro":(-22.896,-43.224,33),"Greenwich":(51.477,0.,46),
          "Mauna Kea":(19.821,-155.468,4205)}
COLORS=("#24798b","#bd5e2d","#655698")


def write(name,obj):
    (OUT/f"{name}.json").write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")


def read(name):
    return json.loads((OUT/f"{name}.json").read_text())


def table(name,header,rows):
    with (OUT/f"{name}.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def stage():
    cfg=json.loads(Path(__file__).with_name("tle.json").read_text())
    ts=load.timescale(builtin=True)
    for v in cfg.values():
        for line in v["lines"]:
            assert len(line)==69
            assert (sum(int(c) for c in line[:68] if c.isdigit())+line[:68].count("-"))%10==int(line[-1])
        sat=EarthSatellite(*v["lines"],v["name"],ts)
        v["epoch_utc"]=sat.epoch.utc_iso(places=3)
    write("manifest",dict(satellites=cfg,stations=STATIONS,timescale_year=2025,threshold_deg=10))


def timescale():
    ts=load.timescale(builtin=True)
    days=np.arange(1,366)
    t=ts.utc(2025,1,days)
    jd_utc=julian_date(2025,1,days)
    # Use split Julian dates to avoid subtracting two full dates near 2.46e6.
    tai_utc=(t.whole-jd_utc+t.tai_fraction)*86400
    tt_tai=(t.tt_fraction-t.tai_fraction)*86400
    tdb_tt=(t.tdb_fraction-t.tt_fraction)*86400000
    table("timescale",["day_2025","tai_minus_utc_s","tt_minus_tai_s","tdb_minus_tt_ms"],
          zip(days,tai_utc,tt_tai,tdb_tt))
    write("timescale",dict(tai_error=float(np.max(abs(tai_utc-37))),tt_error=float(np.max(abs(tt_tai-32.184))),
                           tdb_peak_to_peak_ms=float(np.ptp(tdb_tt)),tdb_ms=tdb_tt.tolist()))


def satellite(ts,cfg):
    return EarthSatellite(*cfg["lines"],cfg["name"],ts)


def propagate(key):
    ts=load.timescale(builtin=True)
    sat=satellite(ts,read("manifest")["satellites"][key])
    minutes=np.arange(1441)
    t=sat.epoch+minutes/1440
    pos=sat.at(t)
    sub=wgs84.subpoint_of(pos)
    # subpoint_of projects onto the ellipsoid; geographic_position_of keeps altitude.
    geo=wgs84.geographic_position_of(pos)
    lat,lon,alt=sub.latitude.degrees,sub.longitude.degrees,geo.elevation.km
    cross=np.where((lat[:-1]<0)&(lat[1:]>=0))[0]
    crossings=cross-lat[cross]/(lat[cross+1]-lat[cross])
    estimate=float(np.diff(crossings).mean())
    expected=float(2*np.pi/sat.model.no_kozai)
    finite=bool(np.isfinite(pos.position.km).all() and np.isfinite(pos.velocity.km_per_s).all())
    table(key,["minute","latitude_deg","longitude_deg","altitude_km"],zip(minutes,lat,lon,alt))
    np.savez_compressed(OUT/f"{key}.npz",lat=lat,lon=lon,alt=alt)
    write(key,dict(alt_min=float(min(alt)),alt_max=float(max(alt)),alt_mean=float(np.mean(alt)),
                   period_minutes=estimate,mean_motion_period_minutes=expected,finite=finite,n=len(minutes),
                   period_error=abs(estimate-expected)))


def passes():
    ts=load.timescale(builtin=True)
    cfg=read("manifest")
    rows=[]
    series={}
    for site,coords in STATIONS.items():
        observer=wgs84.latlon(coords[0],coords[1],elevation_m=coords[2])
        for key in SATELLITES:
            sat=satellite(ts,cfg["satellites"][key])
            top=sat-observer
            t,events=sat.find_events(observer,sat.epoch,sat.epoch+2,altitude_degrees=10)
            a,_,r=top.at(t).altaz()
            rise=None
            culms=[]
            for i,event in enumerate(events):
                if event==0:
                    rise=i
                    culms=[]
                elif event==1 and rise is not None:
                    culms.append(i)
                elif event==2 and rise is not None and culms:
                    j=max(culms,key=lambda q:a.degrees[q])
                    inds=[rise,j,i]
                    hours=(t[inds]-sat.epoch)*24
                    rows.append(dict(station=site,satellite=key,rise=t[rise].utc_iso(places=2),
                                     culmination=t[j].utc_iso(places=2),set=t[i].utc_iso(places=2),
                                     hours=hours.tolist(),altitude=a.degrees[inds].tolist(),ranges=r.km[inds].tolist()))
                    rise=None
            tgrid=sat.epoch+np.arange(2881)/1440
            el,_,_=top.at(tgrid).altaz()
            series[f"{site}:{key}"]=el.degrees
    write("passes",dict(rows=rows,counts={site:sum(r["station"]==site for r in rows) for site in STATIONS}))
    np.savez_compressed(OUT/"elevations.npz",**series)
    table("passes",["station","satellite","rise_utc","culmination_utc","set_utc","peak_altitude_deg","range_at_peak_km"],
          ((z["station"],z["satellite"],z["rise"],z["culmination"],z["set"],z["altitude"][1],z["ranges"][1]) for z in rows))


def report():
    t,p=read("timescale"),read("passes")
    s={key:read(key) for key in SATELLITES}
    bad=[z for z in p["rows"] if z["ranges"][1]>=min(z["ranges"][0],z["ranges"][2])]
    checks=dict(utc=t["tai_error"]<=1e-9,tt=t["tt_error"]<=1e-9,
                relativistic=3.10<=t["tdb_peak_to_peak_ms"]<=3.50,
                orbit_finite=all(z["finite"] for z in s.values()),
                altitude=all(BANDS[k][0]<=z["alt_mean"]<=BANDS[k][1] for k,z in s.items()),
                periods=max(z["period_error"] for z in s.values())<=2,
                ordered=bool(p["rows"]) and all(z["hours"][0]<z["hours"][1]<z["hours"][2] and z["altitude"][1]>=10 for z in p["rows"]),
                range_order=bool(p["rows"]) and not bad,coverage=min(p["counts"].values())>=1)
    write("results",dict(timescale=t,satellites=s,counts=p["counts"],pass_count=len(p["rows"]),range_exceptions=len(bad)))
    write("validation",checks)


def render():
    r=read("results")
    fig,ax=plt.subplots(figsize=(8,3.5),layout="constrained")
    ax.plot(np.arange(1,366),r["timescale"]["tdb_ms"],color=COLORS[0])
    ax.axhline(0,color="gray",ls=":")
    ax.set(xlabel="Day of 2025",ylabel="TDB minus TT (ms)")
    fig.savefig(OUT/"timescale.png",dpi=150)
    plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(11,4),layout="constrained")
    for k,color in zip(SATELLITES,COLORS):
        with np.load(OUT/f"{k}.npz") as data:
            axes[0].scatter(data["lon"],data["lat"],s=2,color=color,label=k.upper())
            axes[1].plot(np.arange(1441)/60,data["alt"],color=color,label=k.upper())
    axes[0].set(xlabel="Longitude (°)",ylabel="Latitude (°)",xlim=(-180,180),ylim=(-90,90))
    axes[0].grid(alpha=.25)
    axes[0].legend(markerscale=4)
    axes[1].set(xlabel="Hours from TLE epoch",ylabel="WGS84 altitude (km)")
    axes[1].legend()
    fig.savefig(OUT/"groundtracks.png",dpi=150)
    plt.close(fig)
    with np.load(OUT/"elevations.npz") as d:
        fig,axes=plt.subplots(3,1,figsize=(10,6),layout="constrained",sharex=True)
        for site,ax in zip(STATIONS,axes):
            for k,color in zip(SATELLITES,COLORS):
                y=d[f"{site}:{k}"]
                ax.plot(np.arange(len(y))/60,np.where(y>=0,y,np.nan),label=k.upper(),color=color)
            ax.axhline(10,color="gray",ls=":")
            ax.set(title=site,ylabel="Elevation (°)",ylim=(0,90))
        axes[0].legend(ncol=3)
        axes[-1].set_xlabel("Hours from each satellite's TLE epoch")
        fig.savefig(OUT/"passes.png",dpi=150)
        plt.close(fig)


if __name__=="__main__":
    key=sys.argv[1]
    if key in SATELLITES:
        propagate(key)
    else:
        {f.__name__:f for f in (stage,timescale,passes,report,render)}[key]()
