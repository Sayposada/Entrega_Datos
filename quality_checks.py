"""Controles de calidad. Falla (código 1) si la base no está en condiciones de publicarse.

Uso:  python -m pipeline.quality_checks
"""
import sys
from . import common as C
from .ingest_security import anio_referencia

def main():
    con = C.connect(); fails = []; info = []
    n_com = con.execute("SELECT COUNT(*) FROM comuna").fetchone()[0]
    if n_com != 21: fails.append(f"Se esperaban 21 comunas/corregimientos y hay {n_com}")
    sin_geo = con.execute("SELECT COUNT(*) FROM comuna WHERE geojson IS NULL").fetchone()[0]
    if sin_geo: fails.append(f"{sin_geo} comunas sin geometría")
    pop = con.execute("SELECT SUM(personas_estimadas) FROM comuna").fetchone()[0] or 0
    if not 2.3e6 <= pop <= 2.9e6: fails.append(f"Población estimada fuera de rango: {pop:,.0f}")
    ins = con.execute("SELECT COUNT(*) FROM ecv_resultado WHERE grupo='Todos' AND comuna>0 AND valor IS NULL").fetchone()[0]
    tot = con.execute("SELECT COUNT(*) FROM ecv_resultado WHERE grupo='Todos' AND comuna>0").fetchone()[0]
    info.append(f"ECV: {ins}/{tot} celdas generales con muestra insuficiente")
    if tot and ins / tot > 0.10: fails.append("Más de 10 % de las celdas generales de la ECV tienen n<30")
    try:
        ref = anio_referencia(con); m = con.execute("SELECT COUNT(DISTINCT mes) FROM seguridad_agregado WHERE anio=?", (ref,)).fetchone()[0]
        info.append(f"Seguridad: año de referencia {ref} con {m} meses"); 
        if m < 12: fails.append(f"El año de referencia {ref} no está completo")
        mx = con.execute("SELECT MAX(anio*100+mes) FROM seguridad_agregado").fetchone()[0]
        info.append(f"Seguridad: último mes cargado {mx}")
        sc = con.execute("SELECT SUM(casos) FROM seguridad_agregado WHERE comuna=0 AND anio=?", (ref,)).fetchone()[0] or 0
        st = con.execute("SELECT SUM(casos) FROM seguridad_agregado WHERE anio=?", (ref,)).fetchone()[0] or 1
        if sc / st > 0.05: fails.append(f"{sc / st:.1%} de los hechos de {ref} no tiene comuna")
    except TypeError: fails.append("No hay datos de seguridad")
    n_of = con.execute("SELECT COUNT(*) FROM oferta WHERE activa=1").fetchone()[0]
    info.append(f"Ofertas activas: {n_of}")
    if n_of == 0: fails.append("No hay ofertas activas")
    sin_c = con.execute("SELECT COUNT(*) FROM oferta WHERE activa=1 AND comuna IS NULL").fetchone()[0]
    if sin_c: info.append(f"Ofertas sin comuna asignada (no se publican): {sin_c}")
    lic = con.execute("SELECT id FROM fuente WHERE tipo='ofertas' AND cumplimiento<>'abierta' AND cargada_en IS NOT NULL").fetchall()
    for (i,) in lic: info.append(f"ATENCIÓN: la fuente de ofertas '{i}' requiere confirmar permiso/licencia antes de publicar")
    print("\n".join(info))
    if fails: print("\nFALLAS:\n- " + "\n- ".join(fails)); sys.exit(1)
    print("\nOK: la base puede publicarse.")

if __name__ == "__main__": main()
