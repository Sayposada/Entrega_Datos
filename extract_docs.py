"""Extrae ofertas de un documento o base de una inmobiliaria y las deja en JSON listo para el pipeline.

    python -m pipeline.extract_docs <archivo|url> [--operacion venta|arriendo] [--out data/raw/ofertas/extraidas/x.json] [--nominatim]

Rutas de lectura
  * CSV / XLSX  -> mapeo DETERMINISTA de columnas (sin IA: es más barato, repetible y no envía datos a terceros).
  * PDF / HTML / texto / URL -> texto troceado + modelo Gemini (requiere `pip install google-genai` y la variable
    GEMINI_API_KEY en el SERVIDOR; nunca en la página web). Modelo configurable con GEMINI_MODEL.
Ubicación: primero por barrio (centroide derivado de MEData, sin enviar nada a internet); opcionalmente Nominatim
(--nominatim: 1 consulta/s, caché local, User-Agent propio). La comuna que devuelva el documento o el modelo se descarta:
se asigna después por coordenadas. Se eliminan teléfonos y correos del texto antes de guardar.
"""
import argparse, json, os, re, sys, time, pathlib, hashlib
from . import common as C
from adapters.json_extractor import inferir_operacion, inferir_tipo, inferir_area, id_estable

TROZO = 18000          # caracteres por llamada al modelo (el script original truncaba a 35.000 y perdía ofertas)
SOLAPE = 600
RE_TEL = re.compile(r"(?:\+?57[\s-]?)?(?:3\d{2}[\s-]?\d{3}[\s-]?\d{4}|\d{3}[\s-]?\d{2}[\s-]?\d{2})\b")
RE_MAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")

PROMPT = """Eres un extractor de datos inmobiliarios. Del texto, extrae CADA inmueble ofertado (venta o arriendo).
Reglas:
- No inventes datos. Si un campo no aparece, déjalo vacío (null).
- precio_cop: número entero en pesos colombianos, sin símbolos ni puntos (si es arriendo, el canon mensual).
- operacion: 'venta' o 'arriendo' si el texto lo dice; si no, null.
- tipo: apartamento, casa, local, oficina, bodega, lote, finca u otro.
- area_m2: área en metros cuadrados si aparece.
- barrio y direccion: tal como aparecen. NO adivines la comuna.
- detalles: resumen corto (habitaciones, baños, parqueadero, estrato, administración). NO incluyas nombres de personas, teléfonos ni correos.
- latitud/longitud: solo si el texto las trae.
Responde solo con JSON: {"ofertas": [ {titulo, operacion, tipo, precio_cop, area_m2, barrio, direccion, detalles, latitud, longitud} ]}.

TEXTO:
"""

def limpiar(s):
    return RE_MAIL.sub("[correo]", RE_TEL.sub("[tel]", str(s))) if s else s

# ---------------------------------------------------------------- lectura
def leer(src):
    """Devuelve ('tabla', DataFrame) o ('texto', str)."""
    import pandas as pd
    s = str(src)
    if re.match(r"^https?://", s):
        import requests
        from bs4 import BeautifulSoup
        r = requests.get(s, timeout=30, headers={"User-Agent": "VivirSeguroMedellin/0.1 (contacto del proyecto)"}); r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for t in soup(["script", "style", "nav", "footer", "header"]): t.decompose()
        return "texto", soup.get_text(separator="\n", strip=True)
    ext = pathlib.Path(s).suffix.lower()
    if ext in (".csv", ".tsv"):
        return "tabla", pd.read_csv(s, sep=None, engine="python", encoding="utf-8-sig")
    if ext in (".xlsx", ".xls"): return "tabla", pd.read_excel(s)
    if ext == ".pdf":
        from pypdf import PdfReader
        return "texto", "\n".join((p.extract_text() or "") for p in PdfReader(s).pages)
    if ext in (".html", ".htm"):
        from bs4 import BeautifulSoup
        return "texto", BeautifulSoup(open(s, encoding="utf-8", errors="ignore").read(), "html.parser").get_text(separator="\n", strip=True)
    return "texto", open(s, encoding="utf-8", errors="ignore").read()

# ---------------------------------------------------------------- ruta determinista (tablas)
COLS = {"titulo": ("titulo", "título", "nombre", "inmueble", "referencia", "descripcion", "descripción"),
        "operacion": ("operacion", "operación", "negocio", "modalidad"), "tipo": ("tipo",),
        "precio_cop": ("precio", "valor", "canon", "pesos"), "area_m2": ("area", "área", "m2", "metraje"),
        "barrio": ("barrio", "sector"), "direccion": ("direccion", "dirección"), "detalles": ("detalle", "observ", "caracter"),
        "latitud": ("latitud", "lat"), "longitud": ("longitud", "lng", "lon"), "estrato": ("estrato",)}

def mapear_columnas(df):
    """Columna del DataFrame -> campo estándar (la primera coincidencia exacta y luego por contenido)."""
    cols = {c: str(c).strip().lower() for c in df.columns}; out = {}
    for campo, claves in COLS.items():
        hit = next((c for c, n in cols.items() if n in claves and c not in out.values()), None) or \
              next((c for c, n in cols.items() if any(k in n for k in claves) and c not in out.values()), None)
        if hit is not None: out[campo] = hit
    return out

def desde_tabla(df, operacion=None):
    m = mapear_columnas(df); faltan = [k for k in ("precio_cop",) if k not in m]
    if faltan: raise SystemExit(f"No encuentro la columna de precio. Columnas del archivo: {list(df.columns)}")
    res = []
    for _, r in df.iterrows():
        g = lambda k: (None if k not in m or str(r[m[k]]) in ("nan", "NaT", "") else r[m[k]])
        res.append({"titulo": g("titulo"), "operacion": g("operacion"), "tipo": g("tipo"), "precio_cop": g("precio_cop"), "area_m2": g("area_m2"),
                    "barrio": g("barrio"), "direccion": g("direccion"), "detalles": g("detalles"), "latitud": g("latitud"), "longitud": g("longitud"), "estrato": g("estrato")})
    return res, m

# ---------------------------------------------------------------- ruta con modelo (texto)
def trozos(texto, n=TROZO, solape=SOLAPE):
    texto = re.sub(r"\n{3,}", "\n\n", texto); out = []; i = 0
    while i < len(texto):
        j = min(len(texto), i + n)
        if j < len(texto):                       # corta en un salto de línea cercano para no partir una oferta
            k = texto.rfind("\n", i + n // 2, j); j = k if k > 0 else j
        out.append(texto[i:j]); i = j - solape if j < len(texto) else j
    return out

def llamar_gemini(prompt):
    """Única función que habla con la API. Se puede reemplazar (pruebas) con otra que reciba el prompt y devuelva texto JSON."""
    try:
        from google import genai
        from google.genai import types
    except ImportError: raise SystemExit("Falta `pip install google-genai` para leer PDF/HTML/texto con IA.")
    if not os.environ.get("GEMINI_API_KEY"): raise SystemExit("Falta la variable de entorno GEMINI_API_KEY (solo en el servidor).")
    cli = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    r = cli.models.generate_content(model=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"), contents=prompt,
                                    config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.0))
    return r.text

def desde_texto(texto, llm=llamar_gemini):
    res = []; vistos = set()
    for t in trozos(texto):
        try: d = json.loads(llm(PROMPT + t))
        except (json.JSONDecodeError, TypeError): continue
        for o in (d.get("ofertas", []) if isinstance(d, dict) else d):
            if isinstance(o, dict) and id_estable(o) not in vistos: vistos.add(id_estable(o)); res.append(o)   # el solape puede repetir ofertas
    return res

# ---------------------------------------------------------------- ubicación
def ubicar(ofertas, usar_nominatim=False, cache_path=None):
    con = C.connect(); lookup = C.barrio_lookup(con); stats = {"con_coordenadas": 0, "por_barrio": 0, "nominatim": 0, "sin_ubicacion": 0}
    cache = json.load(open(cache_path)) if cache_path and pathlib.Path(cache_path).exists() else {}
    last = [0.0]
    def nominatim(q):
        if q in cache: return cache[q]
        import requests
        w = 1.1 - (time.time() - last[0]); time.sleep(max(0, w)); last[0] = time.time()
        try:
            r = requests.get("https://nominatim.openstreetmap.org/search", params={"q": q, "format": "json", "limit": 1, "countrycodes": "co"},
                             headers={"User-Agent": "VivirSeguroMedellin/0.1 (contacto del proyecto)"}, timeout=20).json()
            cache[q] = [float(r[0]["lat"]), float(r[0]["lon"])] if r else None
        except Exception: cache[q] = None
        return cache[q]
    for o in ofertas:
        lat, lon = o.get("latitud"), o.get("longitud")
        try: ok = lat is not None and lon is not None and 6.1 < float(lat) < 6.45 and -75.8 < float(lon) < -75.4
        except (TypeError, ValueError): ok = False
        if ok: o["precision_ubicacion"] = "exacta"; stats["con_coordenadas"] += 1; continue
        o["latitud"] = o["longitud"] = None
        if usar_nominatim and (o.get("direccion") or o.get("barrio")):
            q = f"{o.get('direccion') or ''}, {o.get('barrio') or ''}, Medellín, Antioquia, Colombia"
            p = nominatim(q)
            if p and 6.1 < p[0] < 6.45 and -75.8 < p[1] < -75.4:
                o["latitud"], o["longitud"], o["precision_ubicacion"] = p[0], p[1], "exacta"; stats["nominatim"] += 1; continue
        b = lookup(o.get("barrio")) if o.get("barrio") else None
        if b: o["latitud"], o["longitud"], o["precision_ubicacion"] = round(b[0], 6), round(b[1], 6), "barrio"; stats["por_barrio"] += 1
        else: o["precision_ubicacion"] = None; stats["sin_ubicacion"] += 1
    if cache_path and usar_nominatim: json.dump(cache, open(cache_path, "w"))
    return stats

def completar(ofertas, operacion, fuente_doc):
    for o in ofertas:
        txt = f"{o.get('titulo') or ''} {o.get('detalles') or ''}"
        o["operacion"] = (o.get("operacion") or inferir_operacion(txt) or operacion or "")
        o["operacion"] = str(o["operacion"]).lower() or None
        o["tipo"] = o.get("tipo") or inferir_tipo(txt)
        if not o.get("area_m2"): o["area_m2"] = inferir_area(txt)
        o["detalles"] = limpiar(o.get("detalles")); o["titulo"] = limpiar(o.get("titulo")); o["direccion"] = limpiar(o.get("direccion"))
        o.pop("comuna", None); o["fuente_doc"] = fuente_doc
    return ofertas

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fuente"); ap.add_argument("--operacion", choices=["venta", "arriendo"]); ap.add_argument("--out")
    ap.add_argument("--nominatim", action="store_true", help="geocodifica con Nominatim lo que no se ubique por coordenadas (envía la dirección a un tercero)")
    a = ap.parse_args(argv)
    kind, data = leer(a.fuente); nombre = pathlib.Path(a.fuente).name if not str(a.fuente).startswith("http") else re.sub(r"\W+", "_", a.fuente)[:50]
    if kind == "tabla": ofertas, m = desde_tabla(data, a.operacion); print(f"Tabla: {len(data)} filas; columnas reconocidas: {m}")
    else: ofertas = desde_texto(data); print(f"Texto: {len(data)} caracteres, {len(ofertas)} ofertas encontradas por el modelo")
    ofertas = completar(ofertas, a.operacion, nombre)
    st = ubicar(ofertas, a.nominatim, C.ROOT / "data" / "cache" / "nominatim.json" if a.nominatim else None)
    out = pathlib.Path(a.out or C.ROOT / "data" / "raw" / "ofertas" / "extraidas" / (pathlib.Path(nombre).stem + ".json")); out.parent.mkdir(parents=True, exist_ok=True)
    json.dump({"fuente_doc": nombre, "extraido": C.now(), "ofertas": ofertas}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x))
    print(f"{len(ofertas)} ofertas -> {out}\nUbicación: {st}\nSiguiente paso: make ofertas")

if __name__ == "__main__": main()
