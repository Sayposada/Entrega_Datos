"""CSV con columnas: latitud, longitud, valor, area, tipo (y opcionales: id, barrio, estrato, estado, fecha)."""
import csv
from .base import OfferAdapter

class CsvGenerico(OfferAdapter):
    source_id = "csv_ofertas"
    def read(self, path):
        with open(path, encoding="utf-8-sig", newline="") as fh:
            sample = fh.read(2048); fh.seek(0)
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
            rd = csv.DictReader(fh, dialect=dialect)
            for i, r in enumerate(rd):
                r = {(k or "").strip().lower(): v for k, v in r.items()}
                g = lambda *ks: next((r[k] for k in r if any(k == n or n in k for n in ks)), None)
                yield {"id_externo": g("id") or f"{path.name}:{i}", "tipo": g("tipo") or "Apartamentos", "estado": g("estado"),
                       "barrio": g("barrio"), "estrato": g("estrato"), "area": g("area", "área"), "valor": g("valor", "precio"),
                       "vm2": g("vm2", "valor m"), "lat": g("latitud", "lat"), "lon": g("longitud", "lng", "lon"), "fecha": g("fecha")}
