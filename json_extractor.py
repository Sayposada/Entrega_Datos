"""JSON producido por `pipeline.extract_docs` (documentos o bases de una inmobiliaria).

Cada elemento: titulo, operacion (venta|arriendo), tipo, precio_cop, area_m2, barrio, direccion, detalles,
latitud, longitud, precision_ubicacion ('exacta'|'barrio'), fuente_doc. También acepta el esquema del script original
(precio_cop, latitud, longitud, barrio, detalles, titulo). Se infieren tipo, operación y área desde el texto si faltan.
La comuna que diga el documento (o el modelo) se IGNORA: se asigna por coordenadas.
"""
import json, hashlib, re
from .base import OfferAdapter, num

RE_AREA = re.compile(r"(\d{1,4}(?:[.,]\d{1,2})?)\s*(?:m2|m²|mts2|mts²|metros)", re.I)

def inferir_operacion(txt):
    t = (txt or "").lower()
    if re.search(r"\b(arriendo|arrendar|alquiler|alquila|canon)\b", t): return "arriendo"
    if re.search(r"\b(venta|vendo|se vende|vende)\b", t): return "venta"
    return None

def inferir_tipo(txt):
    t = (txt or "").lower()
    for k, v in (("apartaestudio", "apartamento"), ("apartamento", "apartamento"), ("apto", "apartamento"), ("casa", "casa"), ("local", "local"),
                 ("oficina", "oficina"), ("bodega", "bodega"), ("lote", "lote"), ("finca", "finca")):
        if k in t: return v
    return None

def inferir_area(txt):
    m = RE_AREA.search(txt or "")
    return float(m.group(1).replace(",", ".")) if m else None

def id_estable(o):
    k = "|".join(str(o.get(x) or "").strip().lower() for x in ("titulo", "barrio", "direccion", "precio_cop", "operacion"))
    return hashlib.sha1(k.encode("utf-8")).hexdigest()[:12]

class JsonExtractor(OfferAdapter):
    source_id = "inmobiliarias_docs"
    def read(self, path):
        d = json.load(open(path, encoding="utf-8"))
        items = d.get("ofertas", []) if isinstance(d, dict) else d
        for o in items:
            txt = f"{o.get('titulo') or ''} {o.get('detalles') or ''}"
            operacion = (o.get("operacion") or inferir_operacion(txt) or (d.get("operacion") if isinstance(d, dict) else None) or "").lower() or None
            area = o.get("area_m2") if num(o.get("area_m2")) == num(o.get("area_m2")) else inferir_area(txt)
            yield {"id_externo": o.get("id") or id_estable(o), "tipo": o.get("tipo") or inferir_tipo(txt) or "apartamento", "estado": o.get("estado"),
                   "barrio": o.get("barrio"), "estrato": o.get("estrato"), "area": area, "valor": o.get("precio_cop"), "vm2": None,
                   "lat": o.get("latitud"), "lon": o.get("longitud"), "fecha": o.get("fecha"), "operacion": operacion,
                   "precision": o.get("precision_ubicacion") or "exacta", "direccion": o.get("direccion")}
