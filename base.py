"""Contrato de los adaptadores de ofertas.

Un adaptador lee UNA fuente autorizada y devuelve diccionarios con estas claves (valores sin limpiar):
  id_externo, tipo, estado, barrio, estrato, area, valor, vm2 (opcional), lat, lon, fecha
El pipeline valida, asigna comuna y hace el upsert. Los adaptadores NO deben saltarse las condiciones
de uso de la fuente: solo se habilitan si `cumplimiento` en config/sources.json está aclarado.
"""
from typing import Iterable, Dict, Any

class OfferAdapter:
    source_id: str = ""
    def read(self, path) -> Iterable[Dict[str, Any]]:
        raise NotImplementedError

def num(s):
    import re
    try: return float(re.sub(r"[^\d.\-]", "", str(s)))
    except ValueError: return float("nan")
