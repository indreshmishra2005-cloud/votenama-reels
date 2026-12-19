"""Prepare UP assembly boundaries for the renderer: two simplification levels + state outline.
Source: datameet/maps assembly-constituencies/India_AC.shp (CC BY 2.5 India; ECI polling-station data). Seat key = AC_NO == official seat_no."""
import pickle, pathlib
import numpy as np, shapefile
from shapely.geometry import shape, Polygon, MultiPolygon
from shapely.ops import unary_union
ROOT = pathlib.Path(__file__).resolve().parent.parent
sf = shapefile.Reader("/home/user/datameet/maps/assembly-constituencies/India_AC.shp", encoding="latin-1")
geo = {}
for sr in sf.shapeRecords():
    r = sr.record
    if r["ST_NAME"] != "UTTAR PRADESH":
        continue
    g = shape(sr.shape.__geo_interface__)
    if not g.is_valid:
        g = g.buffer(0)
    geo[int(r["AC_NO"])] = g

def rings(g, tol):
    s = g.simplify(tol, preserve_topology=True)
    polys = list(s.geoms) if isinstance(s, MultiPolygon) else [s]
    return [np.array(p.exterior.coords) for p in polys if not p.is_empty and p.area > tol * tol * 4]

out = {"far": {}, "near": {}, "bbox": {}, "centroid": {}}
for n, g in geo.items():
    out["far"][n] = rings(g, 0.012)
    out["near"][n] = rings(g, 0.0015)
    out["bbox"][n] = g.bounds
    c = g.representative_point(); out["centroid"][n] = (c.x, c.y)
state = unary_union([g.buffer(0.004) for g in geo.values()]).simplify(0.01)
out["state"] = [np.array(p.exterior.coords) for p in (state.geoms if hasattr(state, "geoms") else [state])]
(ROOT / "data" / "geo").mkdir(exist_ok=True)
pickle.dump(out, open(ROOT / "data" / "geo" / "up_seats.pkl", "wb"))
print("seats:", len(geo), "| far pts:", sum(len(r) for v in out["far"].values() for r in v), "| near pts:", sum(len(r) for v in out["near"].values() for r in v))
print("state rings:", len(out["state"]))
