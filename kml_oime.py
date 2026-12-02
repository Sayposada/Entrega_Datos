"""KML exportado de capas de My Maps del Observatorio Inmobiliario (campos en ExtendedData)."""
from xml.etree import ElementTree as ET
from .base import OfferAdapter
NS = "{http://www.opengis.net/kml/2.2}"

class KmlOime(OfferAdapter):
    source_id = "oime_ofertas"
    def read(self, path):
        root = ET.parse(path).getroot()
        for folder in root.iter(NS + "Folder"):
            cap = (folder.find(NS + "name").text or "").replace("_", " ")
            for pm in folder.findall(NS + "Placemark"):
                d = {x.get("name").upper(): (x.find(NS + "value").text if x.find(NS + "value") is not None else "") for x in pm.iter(NS + "Data")}
                c = pm.find(".//" + NS + "coordinates")
                if c is None or not c.text: continue
                lon, lat = [float(v) for v in c.text.strip().split(",")[:2]]
                yield {"id_externo": (pm.find(NS + "name").text or "").strip(), "tipo": d.get("TIPO PREDIO") or cap, "estado": d.get("ESTADO"),
                       "barrio": d.get("BARRIO"), "estrato": d.get("ESTRATO"), "area": d.get("AREA PRIVADA"),
                       "valor": d.get("VALOR COMERCIAL"), "vm2": d.get("VALOR M²"), "lat": lat, "lon": lon, "fecha": d.get("FECHA DE INGRESO")}
