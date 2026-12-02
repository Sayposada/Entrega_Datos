"""Utilidades comunes del pipeline."""
import json, sqlite3, datetime, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "db" / "vivir_seguro.sqlite"
CONFIG = json.load(open(ROOT / "config" / "sources.json", encoding="utf-8"))

def now(): return datetime.datetime.now().replace(microsecond=0).isoformat()

def connect(path=None):
    path = pathlib.Path(path or DB_PATH)
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript((ROOT / "db" / "schema.sql").read_text(encoding="utf-8"))
    cols = {r[1] for r in con.execute("PRAGMA table_info(oferta)")}      # migración de bases creadas antes
    if "operacion" not in cols: con.execute("ALTER TABLE oferta ADD COLUMN operacion TEXT NOT NULL DEFAULT 'venta'")
    if "precision_ubicacion" not in cols: con.execute("ALTER TABLE oferta ADD COLUMN precision_ubicacion TEXT NOT NULL DEFAULT 'exacta'")
    return con

def source(src_id):
    return next(s for s in CONFIG["fuentes"] if s["id"] == src_id)

def register_source(con, src_id, fecha_corte=None):
    s = source(src_id)
    con.execute("""INSERT INTO fuente(id,nombre,tipo,url,licencia,cumplimiento,fecha_corte,cargada_en)
        VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET nombre=excluded.nombre, url=excluded.url,
        licencia=excluded.licencia, cumplimiento=excluded.cumplimiento,
        fecha_corte=COALESCE(excluded.fecha_corte, fuente.fecha_corte), cargada_en=excluded.cargada_en""",
        (s["id"], s["nombre"], s["tipo"], s.get("url"), s.get("licencia"), s["cumplimiento"], fecha_corte, now()))

def log_run(con, paso, fuente_id=None, leidas=None, validas=None, descartadas=None, notas=None, inicio=None):
    con.execute("INSERT INTO corrida(fuente_id,paso,inicio,fin,filas_leidas,filas_validas,filas_descartadas,notas) VALUES(?,?,?,?,?,?,?,?)",
                (fuente_id, paso, inicio or now(), now(), leidas, validas, descartadas, notas))

# --- geografía ---------------------------------------------------------------
KM_X, KM_Y = 111.32 * 0.99405, 110.57   # km por grado en lon/lat a ~6.25° N

def pip(pt, ring):
    x, y = pt; ins = False; j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]; xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: ins = not ins
        j = i
    return ins

def load_polygons(con):
    """Devuelve {codigo: [anillos exteriores (lon,lat)]} desde la tabla comuna."""
    out = {}
    for cod, gj in con.execute("SELECT codigo, geojson FROM comuna WHERE geojson IS NOT NULL"):
        g = json.loads(gj)
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        out[cod] = [p[0] for p in polys]
    return out

def comuna_de(lon, lat, polys, max_km=3.0):
    """Comuna que contiene el punto; si cae fuera de todas, la más cercana a menos de max_km; si no, 0."""
    for cod, rings in polys.items():
        for r in rings:
            if pip((lon, lat), r): return cod
    best, bd = 0, max_km
    for cod, rings in polys.items():
        for r in rings:
            for (x, y) in r[::4]:
                d = ((x - lon) * KM_X) ** 2 + ((y - lat) * KM_Y) ** 2
                if d < bd * bd: bd, best = d ** .5, cod
    return best


# --- barrios -----------------------------------------------------------------
import re, unicodedata
def norm_barrio(s):
    """'Bombona No.1', 'BOMBONA # 1' -> 'bombona 1' (sin tildes, sin 'No.'/'#')."""
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(no|nro|n)\b\.?|#|°|º", " ", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def barrio_lookup(con):
    """Devuelve función nombre -> (lat, lon, comuna) | None, con coincidencia exacta, por prefijo y aproximada."""
    import difflib
    rows = con.execute("SELECT nombre_norm, comuna, lat, lon, n FROM barrio_centroide").fetchall()
    by = {}
    for nn, c, la, lo, n in rows: by.setdefault(nn, []).append((c, la, lo, n))
    names = list(by)
    def f(nombre):
        k = norm_barrio(nombre)
        if not k: return None
        hit = [k] if k in by else [x for x in names if x.startswith(k + " ") or k.startswith(x + " ")]
        if not hit:
            hit = difflib.get_close_matches(k, names, n=1, cutoff=0.86)
        if not hit: return None
        pts = [p for h in hit for p in by[h]]
        w = sum(p[3] for p in pts)
        # si el nombre coincide con barrios de comunas distintas (p. ej. 'La Esperanza'), no se adivina
        if len({p[0] for p in pts}) > 1 and len(hit) == 1: return None
        return (sum(p[1] * p[3] for p in pts) / w, sum(p[2] * p[3] for p in pts) / w, max(pts, key=lambda p: p[3])[0])
    return f
