"""Geometría de comunas -> comuna.geojson.

1) Si existe data/raw/geo/comunas.geojson (límites OFICIALES de GeoMedellín, propiedad con el código de comuna) se usa tal cual.
2) Si no, se DERIVA una silueta aproximada de los hechos georreferenciados de MEData (solo para visualizar).
Reemplazar por el GeoJSON oficial es el primer paso recomendado para un producto institucional.
"""
import json, pathlib, warnings
import numpy as np, pandas as pd
from . import common as C
warnings.filterwarnings("ignore")
KEYS = ["codigo", "CODIGO", "COMUNA", "comuna", "codigo_comuna", "CODIGO_COMUNA", "cod_comuna"]

def from_official(path, con):
    gj = json.load(open(path, encoding="utf-8")); n = 0
    for f in gj["features"]:
        pr = f["properties"]; k = next((k for k in KEYS if k in pr), None)
        if k is None: continue
        try: cod = int(str(pr[k]).lstrip("0") or 0)
        except ValueError: continue
        g = f["geometry"]
        if g["type"] == "Polygon": g = {"type": "MultiPolygon", "coordinates": [g["coordinates"]]}
        n += con.execute("UPDATE comuna SET geojson=? WHERE codigo=?", (json.dumps(g, separators=(",", ":")), cod)).rowcount
    return n

def derive(con):
    import cv2
    from scipy import ndimage as ndi
    from scipy.spatial import cKDTree
    from skimage import measure
    src = C.source("medata_hurtos")["archivos"]; ref = []
    for tipo, rel in src.items():
        if tipo == "extorsion": continue
        p = C.ROOT / rel
        if not p.exists(): continue
        d = pd.read_csv(p, usecols=["latitud", "longitud", "codigo_comuna"], low_memory=False)
        cc = d["codigo_comuna"].astype(str)
        d["c"] = pd.to_numeric(cc.where(cc.str.match(r"^\d+$")), errors="coerce")
        d = d[d.latitud.between(6.1, 6.4) & d.longitud.between(-75.75, -75.45) & d.c.notna()]
        ref.append(d[["latitud", "longitud", "c"]])
    ref = pd.concat(ref)
    def clean(g):
        my, mx = g.latitud.median(), g.longitud.median(); dist = np.hypot(g.latitud - my, g.longitud - mx)
        return g[dist <= max(4 * dist.median(), 0.02)]
    ref = pd.concat([clean(g).assign(c=k) for k, g in ref.groupby("c")])
    tree = cKDTree(ref[["latitud", "longitud"]].values); rc = ref.c.astype(int).values
    lat0, lat1, lon0, lon1 = 6.12, 6.39, -75.72, -75.44; NY, NX = 540, 560
    gl = np.linspace(lat1, lat0, NY); gn = np.linspace(lon0, lon1, NX)
    G = np.c_[np.repeat(gl, NX), np.tile(gn, NY)]
    dist, idx = tree.query(G, k=25)
    lab = pd.DataFrame(rc[idx]).mode(axis=1)[0].astype(int).values
    lab = np.where(dist[:, 0] < 0.0038, lab, 0).reshape(NY, NX)
    occ = cv2.morphologyEx((lab > 0).astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21)))
    filled = lab.copy(); m = (occ > 0) & (lab == 0)
    _, (iy, ix) = ndi.distance_transform_edt(lab == 0, return_indices=True)
    filled[m] = lab[iy[m], ix[m]]; filled = ndi.median_filter(filled, size=5)
    lat_of = lambda y: lat1 - (lat1 - lat0) * y / (NY - 1); lon_of = lambda x: lon0 + (lon1 - lon0) * x / (NX - 1)
    n = 0
    for c in [c for c in np.unique(lab) if c > 0]:
        mask = cv2.morphologyEx((filled == c).astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
        k, cl, st, _ = cv2.connectedComponentsWithStats(mask); keep = np.zeros_like(mask)
        big = st[1:, cv2.CC_STAT_AREA].max() if k > 1 else 0
        for i in range(1, k):
            if st[i, cv2.CC_STAT_AREA] >= max(40, 0.04 * big): keep[cl == i] = 1
        sm = ndi.gaussian_filter(keep.astype(float), 1.6); polys = []
        for cn in measure.find_contours(np.pad(sm, 1), 0.5):
            if len(cn) < 20: continue
            pts = (cn - 1)[:, ::-1].astype(np.float32).reshape(-1, 1, 2)
            ap = cv2.approxPolyDP(pts, 0.9, True).reshape(-1, 2)
            if len(ap) < 4: continue
            ring = [[round(float(lon_of(float(x))), 5), round(float(lat_of(float(y))), 5)] for x, y in ap]; ring.append(ring[0])
            a = 0.5 * abs(sum(ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1] for i in range(len(ring) - 1)))
            polys.append((a, ring))
        polys.sort(key=lambda t: -t[0]); polys = [p for p in polys if p[0] > polys[0][0] * 0.10]
        g = {"type": "MultiPolygon", "coordinates": [[p[1]] for p in polys]}
        n += con.execute("UPDATE comuna SET geojson=? WHERE codigo=?", (json.dumps(g, separators=(",", ":")), int(c))).rowcount
    return n

def main():
    t0 = C.now(); con = C.connect(); off = C.ROOT / "data/raw/geo/comunas.geojson"
    if off.exists(): n = from_official(off, con); modo = "oficial"
    else: n = derive(con); modo = "derivada de hechos georreferenciados (aproximada)"
    C.log_run(con, "build_geometry", None, None, n, None, modo, inicio=t0); con.commit()
    print(f"Geometría {modo}: {n} comunas")

if __name__ == "__main__": main()
