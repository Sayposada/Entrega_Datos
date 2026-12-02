"""PLANTILLA SIN IMPLEMENTAR para un feed de ofertas con convenio (API oficial de un portal inmobiliario).

Para activarla hace falta: (1) convenio o autorización escrita, (2) credenciales en variables de entorno,
(3) revisar términos de uso y límites de la API. Debe devolver el mismo contrato que base.OfferAdapter.
No se incluye código de extracción de sitios web: Airbnb y los portales de venta prohíben la extracción
automatizada sin autorización (ver docs/FUENTES.md).
"""
from .base import OfferAdapter

class FeedLicenciado(OfferAdapter):
    source_id = "feed_licenciado"
    def read(self, path=None):
        raise NotImplementedError("Feed licenciado sin configurar: ver docs/FUENTES.md")
