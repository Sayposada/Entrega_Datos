"""Carga ofertas de vivienda desde las fuentes habilitadas (adaptadores) con validación y seguimiento de vigencia.

Por oferta se guarda primera_vez / ultima_vez; las ofertas de una fuente que no aparecen en su última carga
completa quedan activa=0 (así la base distingue lo vigente de lo histórico).

Uso:  python -m pipeline.ingest_offers [--fuente oime_ofertas]
"""
import argparse, glob, math, importlib, pathlib
from . import common as C
from adapters.base import num

ADAPTERS = {"kml_oime": ("adapters.kml_oime", "KmlOime"), "csv_generico": ("adapters.csv_generico", "CsvGenerico"),
            "feed_licenciado": ("adapters.feed_licenciado", "FeedLicenciado"),
            "json_extractor": ("adapters.json_extractor", "JsonExtractor")}
# rangos plausibles por operación (venta: valor total; arriendo: canon mensual)
RANGOS = {"venta": {"valor": (2e7, None), "vm2": (5e5, 2.5e7)}, "arriendo": {"valor": (2e5, 3e7), "vm2": (3e3, 1.5e5)}}
TIPOS = [("casa", "Casas"), ("local", "Locales"), ("bodega", "Bodegas"), ("oficina", "Oficinas"), ("parque", "Parqueaderos"),
         ("finca", "Fincas y lotes"), ("lote", "Fincas y lotes"), ("apart", "Apartamentos"), ("apto", "Apartamentos")]

def tipo_norm(t):
    t = str(t or "").lower()
    return next((v for k, v in TIPOS if k in t), "Apartamentos" if not t else str(t).title()[:30])

def fecha_iso(s):
    s = str(s or "")[:10]
    if len(s) == 10 and s[2] == "-" and s[5] == "-": return f"{s[6:]}-{s[3:5]}-{s[:2]}"   # dd-mm-aaaa
    return s or None

def validate(r, polys, barrio=None):
    """Devuelve (fila_limpia | None, motivo). `barrio`: función nombre -> (lat, lon, comuna) para ofertas sin coordenadas."""
    operacion = str(r.get("operacion") or "venta").lower()
    if operacion not in RANGOS: return None, "operación no indicada o desconocida"
    lat, lon, valor, area, vm2 = num(r["lat"]), num(r["lon"]), num(r["valor"]), num(r["area"]), num(r.get("vm2"))
    precision = str(r.get("precision") or "exacta")
    if (math.isnan(lat) or math.isnan(lon)) and barrio and r.get("barrio"):
        b = barrio(r["barrio"])
        if b: lat, lon, precision = b[0], b[1], "barrio"
    if precision not in ("exacta", "barrio"): precision = "exacta"
    if any(map(math.isnan, (lat, lon))): return None, "sin ubicación (ni coordenadas ni barrio reconocido)"
    if math.isnan(valor): return None, "sin precio"
    if math.isnan(area): return None, "sin área"
    derivado = math.isnan(vm2) or vm2 <= 0
    if derivado: vm2 = valor / area if area > 0 else float("nan")
    tipo = tipo_norm(r["tipo"]); rg = RANGOS[operacion]
    if valor < rg["valor"][0]: return None, "valor < 20 millones" if operacion == "venta" else "canon < $200.000"
    if rg["valor"][1] and valor > rg["valor"][1]: return None, "canon > $30 millones"
    if area < 10: return None, "área < 10 m²"
    if not (rg["vm2"][0] <= vm2 <= rg["vm2"][1]): return None, "valor por m² fuera de rango"
    # la coherencia valor/área vs valor m² solo se puede comprobar si la fuente trae el valor m² por separado
    if operacion == "venta" and not derivado and tipo != "Fincas y lotes" and abs(valor / area / vm2 - 1) > 0.15: return None, "valor/área no coincide con valor m²"
    if not (6.1 < lat < 6.45 and -75.8 < lon < -75.4): return None, "fuera del Valle de Aburrá"
    es = num(r.get("estrato"))
    return {"id": str(r["id_externo"]), "tipo": tipo, "estado": (str(r.get("estado") or "").title() or None), "barrio": (str(r.get("barrio") or "").title() or None),
            "comuna": C.comuna_de(lon, lat, polys) or None, "estrato": int(es) if es == es and 1 <= es <= 6 else None,
            "area": round(area, 1), "valor": round(valor), "vm2": round(vm2), "lat": lat, "lon": lon, "fecha": fecha_iso(r.get("fecha")),
            "operacion": operacion, "precision": precision}, None

def run_source(con, src, polys):
    barrio = C.barrio_lookup(con)
    t0 = C.now(); ad_mod, ad_cls = ADAPTERS[src["adaptador"]]
    adapter = getattr(importlib.import_module(ad_mod), ad_cls)()
    files = sorted(glob.glob(str(C.ROOT / src["archivos"][0]))) if src.get("archivos") else []
    if not files and src["adaptador"] != "feed_licenciado":
        print(f"  [omitida] {src['id']}: no hay archivos en {src['archivos']}"); return
    C.register_source(con, src["id"])   # la fuente debe existir antes de insertar ofertas (llave foránea)
    leidas = validas = 0; motivos = {}; vistas = set(); run = C.now()
    for fpath in files or [None]:
        for r in adapter.read(pathlib.Path(fpath) if fpath else None):
            leidas += 1
            row, why = validate(r, polys, barrio)
            if row is None: motivos[why] = motivos.get(why, 0) + 1; continue
            validas += 1; vistas.add(row["id"])
            con.execute("""INSERT INTO oferta(fuente_id,id_externo,tipo,estado,barrio,comuna,estrato,area_m2,valor,valor_m2,lat,lon,operacion,precision_ubicacion,fecha_captura,primera_vez,ultima_vez,activa)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1) ON CONFLICT(fuente_id,id_externo) DO UPDATE SET tipo=excluded.tipo,estado=excluded.estado,
                barrio=excluded.barrio,comuna=excluded.comuna,estrato=excluded.estrato,area_m2=excluded.area_m2,valor=excluded.valor,valor_m2=excluded.valor_m2,
                lat=excluded.lat,lon=excluded.lon,operacion=excluded.operacion,precision_ubicacion=excluded.precision_ubicacion,fecha_captura=excluded.fecha_captura,ultima_vez=excluded.ultima_vez,activa=1""",
                (src["id"], row["id"], row["tipo"], row["estado"], row["barrio"], row["comuna"], row["estrato"], row["area"], row["valor"], row["vm2"],
                 row["lat"], row["lon"], row["operacion"], row["precision"], row["fecha"], run, run))
    # vigencia: lo que ya no aparece en la carga completa de esta fuente pasa a inactivo
    if vistas:
        con.execute(f"UPDATE oferta SET activa=0 WHERE fuente_id=? AND ultima_vez<?", (src["id"], run))
    mx = con.execute("SELECT MAX(fecha_captura) FROM oferta WHERE fuente_id=?", (src["id"],)).fetchone()[0]
    C.register_source(con, src["id"], fecha_corte=mx)
    C.log_run(con, "ingest_offers", src["id"], leidas, validas, leidas - validas, "; ".join(f"{k}: {v}" for k, v in motivos.items()), inicio=t0)
    print(f"  {src['id']}: {leidas} leídas, {validas} válidas, descartadas por motivo {motivos}")

def main(only=None):
    con = C.connect(); polys = C.load_polygons(con)
    if not polys: raise SystemExit("Faltan polígonos: corre antes pipeline.build_geometry")
    for src in C.CONFIG["fuentes"]:
        if src["tipo"] != "ofertas" or src.get("habilitada") is False: continue
        if only and src["id"] != only: continue
        run_source(con, src, polys)
    con.commit()

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--fuente"); main(ap.parse_args().fuente)
