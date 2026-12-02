"""Centroides de barrio a partir de los hechos georreferenciados de MEData (solo nombre de barrio y coordenadas).

Sirven para ubicar ofertas que llegan sin coordenadas (documentos de inmobiliarias) sin enviar direcciones a un
geocodificador externo. La ubicación resultante es aproximada (centro del barrio) y se marca como tal.
"""
import pandas as pd, numpy as np
from . import common as C

def main():
    t0 = C.now(); con = C.connect(); frames = []
    for tipo, rel in C.source("medata_hurtos")["archivos"].items():
        p = C.ROOT / rel
        if not p.exists(): continue
        d = pd.read_csv(p, usecols=["nombre_barrio", "latitud", "longitud", "codigo_comuna"], low_memory=False)
        cc = d["codigo_comuna"].astype(str)
        d["comuna"] = pd.to_numeric(cc.where(cc.str.match(r"^\d+$")), errors="coerce")
        d = d[d.latitud.between(6.1, 6.45) & d.longitud.between(-75.8, -75.4) & d.comuna.notna() & d.nombre_barrio.notna()]
        frames.append(d)
    if not frames: print("Sin archivos de seguridad: no se actualizan los centroides de barrio."); return
    d = pd.concat(frames); d = d[~d.nombre_barrio.str.lower().str.contains("sin dato")]
    d["nn"] = d.nombre_barrio.map(C.norm_barrio); d["comuna"] = d.comuna.astype(int)
    rows = []
    for (nn, c), g in d.groupby(["nn", "comuna"]):
        if len(g) < 30 or not nn: continue
        my, mx = g.latitud.median(), g.longitud.median(); dist = np.hypot(g.latitud - my, g.longitud - mx)
        g = g[dist <= max(3 * dist.median(), 0.004)]
        rows.append((nn, int(c), g.nombre_barrio.mode()[0], float(g.latitud.median()), float(g.longitud.median()), int(len(g))))
    con.execute("DELETE FROM barrio_centroide"); con.executemany("INSERT INTO barrio_centroide VALUES(?,?,?,?,?,?)", rows)
    C.log_run(con, "build_barrios", "medata_hurtos", len(d), len(rows), None, "centroides por barrio (n>=30)", inicio=t0); con.commit()
    print(f"Centroides de barrio: {len(rows)}")

if __name__ == "__main__": main()
