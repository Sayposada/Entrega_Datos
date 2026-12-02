"""Carga hechos de seguridad (MEData) como AGREGADOS por año, mes, comuna y tipo.

No se guardan datos de las víctimas (sexo, edad, ocupación, etc.): solo conteos.
Se puede volver a correr con archivos nuevos (p. ej. 2024-2025): reemplaza los agregados de cada tipo.

Uso:  python -m pipeline.ingest_security [--dir data/raw/seguridad]
"""
import argparse, pathlib
import pandas as pd
from . import common as C

COLS = ["fecha_hecho", "cantidad", "codigo_comuna"]

def main(base=None):
    t0 = C.now(); con = C.connect(); src = C.source("medata_hurtos")
    total_in = total_ok = 0; max_fecha = None
    for tipo, rel in src["archivos"].items():
        path = pathlib.Path(base) / pathlib.Path(rel).name if base else C.ROOT / rel
        if not path.exists(): print(f"  [omitido] {tipo}: no existe {path}"); continue
        d = pd.read_csv(path, usecols=COLS, low_memory=False)
        f = pd.to_datetime(d["fecha_hecho"].str[:10], errors="coerce")
        cc = pd.to_numeric(d["codigo_comuna"].astype(str).where(d["codigo_comuna"].astype(str).str.match(r"^\d+$")), errors="coerce").fillna(0).astype(int)
        d = pd.DataFrame({"anio": f.dt.year, "mes": f.dt.month, "comuna": cc, "casos": pd.to_numeric(d["cantidad"], errors="coerce").fillna(1)}).dropna(subset=["anio"])
        d = d[d["anio"] >= 2010]
        g = d.groupby(["anio", "mes", "comuna"], as_index=False)["casos"].sum()
        con.execute("DELETE FROM seguridad_agregado WHERE tipo=?", (tipo,))
        con.executemany("INSERT INTO seguridad_agregado VALUES(?,?,?,?,?)",
                        [(int(r.anio), int(r.mes), int(r.comuna), tipo, int(r.casos)) for r in g.itertuples()])
        total_in += len(d); total_ok += int(d.shape[0] - (d["comuna"] == 0).sum())
        mf = f.max(); max_fecha = mf if max_fecha is None or mf > max_fecha else max_fecha
        print(f"  {tipo}: {len(d)} hechos, último {mf.date()}")
    C.register_source(con, "medata_hurtos", fecha_corte=str(max_fecha.date()) if max_fecha is not None else None)
    C.log_run(con, "ingest_security", "medata_hurtos", total_in, total_ok, total_in - total_ok, "hechos sin comuna quedan en comuna=0", inicio=t0)
    con.commit()

def anio_referencia(con):
    """Último año completo (con datos en diciembre) o el configurado en sources.json."""
    cfg = C.CONFIG.get("anio_referencia_seguridad", "auto")
    if cfg != "auto": return int(cfg)
    r = con.execute("SELECT MAX(anio) FROM seguridad_agregado WHERE mes=12").fetchone()[0]
    return int(r)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--dir"); a = ap.parse_args(); main(a.dir)
