"""Exporta la base a web/datos_mvp.json (lo que consume la página). Todo sale de la base, nada está escrito a mano.

Uso:  python -m pipeline.build_site_data [--out web/datos_mvp.json]
"""
import argparse, json, statistics
from . import common as C
from .ingest_security import anio_referencia

TIPOS = {"persona": "Hurto a persona", "moto": "Hurto de moto", "carro": "Hurto de carro", "residencia": "Hurto a residencia",
         "comercio": "Hurto a establecimiento comercial", "extorsion": "Extorsión"}
GRUPOS = ["Estratos 1-2", "Estratos 3-4", "Estratos 5-6"]

def med(a): return statistics.median(a) if a else None
def q(a, p): a = sorted(a); return a[min(len(a) - 1, int(p * len(a)))]

def main(out):
    con = C.connect(); con.row_factory = None
    ref = anio_referencia(con); anios = list(range(ref - 5, ref + 1))
    com = {r[0]: r for r in con.execute("SELECT codigo,nombre,tipo,hogares_muestra,personas_muestra,hogares_estimados,personas_estimadas,geojson FROM comuna ORDER BY codigo")}
    P = sum(r[6] for r in com.values())
    # ---- ECV
    ind = con.execute("SELECT id,tema,nombre,variables,unidad_de_analisis,cuenta_como_bueno,preguntas FROM ecv_indicador ORDER BY rowid").fetchall()
    ind_meta = [{"id": i[0], "tema": i[1], "nombre": i[2], "variables_ecv": i[3], "unidad_de_analisis": i[4], "cuenta_como_bueno": i[5], "preguntas": i[6].split(" | ")} for i in ind]
    temas = list(dict.fromkeys(i["tema"] for i in ind_meta))
    R = {}
    for iid, c, g, n, v, moe, conf in con.execute("SELECT indicador_id,comuna,grupo,n,valor,margen_error_95,confiabilidad FROM ecv_resultado"):
        R[(iid, c, g)] = (v, n, moe, conf)
    def cell(iid, c, g, with_dif=True):
        v, n, moe, conf = R[(iid, c, g)]
        if v is None: return {"valor": None, "n": n, "confiabilidad": "insuficiente"}
        x = {"valor": v, "n": n, "margen_error_95": moe, "confiabilidad": conf}
        cv = R[(iid, 0, g)][0]
        if with_dif and cv is not None: x["dif_vs_ciudad_pp"] = round(v - cv, 1)
        return x
    ciudad_ecv = {i["id"]: cell(i["id"], 0, "Todos", False) for i in ind_meta}
    nombres = {i["id"]: i["nombre"] for i in ind_meta}
    # ---- Seguridad
    S = {}
    for anio, comuna, tipo, casos in con.execute("SELECT anio,comuna,tipo,SUM(casos) FROM seguridad_agregado WHERE comuna>0 GROUP BY anio,comuna,tipo"):
        S[(anio, comuna, tipo)] = casos
    tot_ciudad = {t: sum(S.get((ref, c, t), 0) for c in com) for t in TIPOS}
    ciudad_seg = {t: {"nombre": TIPOS[t], "casos": tot_ciudad[t], "tasa_x10mil": round(tot_ciudad[t] / P * 1e4, 1)} for t in TIPOS}
    ciudad_seg["_total"] = {"casos": sum(tot_ciudad.values()), "tasa_x10mil": round(sum(tot_ciudad.values()) / P * 1e4, 1)}
    sin_comuna = {t: int(con.execute("SELECT COALESCE(SUM(casos),0) FROM seguridad_agregado WHERE comuna=0 AND tipo=? AND anio=?", (t, ref)).fetchone()[0]) for t in TIPOS}
    # ---- Ofertas
    cols = "fuente_id,id_externo,tipo,estado,barrio,comuna,estrato,area_m2,valor,valor_m2,lat,lon,fecha_captura,operacion,precision_ubicacion"
    of = con.execute(f"SELECT {cols} FROM oferta WHERE activa=1 AND comuna IS NOT NULL AND tipo<>'Fincas y lotes' ORDER BY valor").fetchall()
    puntos = [{"id": r[1], "tipo": r[2], "estado": r[3] or "Sin dato", "barrio": r[4] or "Sin dato", "comuna": r[5], "estrato": r[6], "area_m2": r[7], "valor": int(r[8]),
               "valor_m2": int(r[9]), "lat": round(r[10], 6), "lon": round(r[11], 6), "fecha": r[12] or "", "operacion": r[13], "precision": r[14]} for r in of]
    fechas = [p["fecha"] for p in puntos if p["fecha"]]
    fuentes = {r[0]: r for r in con.execute("SELECT id,nombre,tipo,url,licencia,cumplimiento,fecha_corte,cargada_en FROM fuente")}
    comunas = []
    for cod, r in com.items():
        e = {"codigo": cod, "nombre": r[1], "tipo": r[2], "muestra": {"hogares": r[3], "personas": r[4]}, "estimado": {"hogares": r[5], "personas": r[6]},
             "indicadores": {i["id"]: cell(i["id"], cod, "Todos") for i in ind_meta},
             "por_estrato": {g: {i["id"]: cell(i["id"], cod, g) for i in ind_meta} for g in GRUPOS}}
        cand = [(k, v["dif_vs_ciudad_pp"]) for k, v in e["indicadores"].items() if v["valor"] is not None and abs(v.get("dif_vs_ciudad_pp", 0)) >= 5]
        e["destaca_en"] = [{"id": k, "indicador": nombres[k], "dif_vs_ciudad_pp": d} for k, d in sorted([x for x in cand if x[1] > 0], key=lambda t: -t[1])[:4]]
        e["por_mejorar"] = [{"id": k, "indicador": nombres[k], "dif_vs_ciudad_pp": d} for k, d in sorted([x for x in cand if x[1] < 0], key=lambda t: t[1])[:4]]
        tipos = {}
        for t in TIPOS:
            serie = {y: S.get((y, cod, t), 0) for y in anios}; n = serie[ref]; tasa = round(n / r[6] * 1e4, 1)
            c = ciudad_seg[t]["tasa_x10mil"]
            tipos[t] = {"nombre": TIPOS[t], "casos": n, "tasa_x10mil": tasa, "serie_anual": serie, "vs_ciudad": round(tasa / c, 2) if c > 0 else None}
        tot = sum(v["casos"] for v in tipos.values())
        e["seguridad"] = {"tipos": tipos, "total": tot, "tasa_total_x10mil": round(tot / r[6] * 1e4, 1),
                          "serie_total": {y: sum(v["serie_anual"][y] for v in tipos.values()) for y in anios}}
        x = [p for p in puntos if p["comuna"] == cod]; xv = [p for p in x if p["operacion"] == "venta"]; xa = [p for p in x if p["operacion"] == "arriendo"]
        res = {"total": len(x), "venta": len(xv), "arriendo_n": len(xa), "por_tipo": {}}
        for p in xv: res["por_tipo"][p["tipo"]] = res["por_tipo"].get(p["tipo"], 0) + 1
        fa = [p for p in xa if p["tipo"] == "Apartamentos"]      # arriendo: canon mensual
        res["arriendo"] = ({"n": len(fa), "canon_mediano": int(med([p["valor"] for p in fa])), "valor_m2_mediana": int(med([p["valor_m2"] for p in fa])), "area_mediana_m2": round(med([p["area_m2"] for p in fa]))}
                           if len(fa) >= 10 else {"n": len(fa), "canon_mediano": None, "nota": "menos de 10 ofertas de arriendo: sin estadística"})
        for k, t in (("apartamento", "Apartamentos"), ("casa", "Casas")):
            f = [p for p in xv if p["tipo"] == t]
            res[k] = ({"n": len(f), "valor_m2_mediana": int(med([p["valor_m2"] for p in f])), "valor_m2_p25": int(q([p["valor_m2"] for p in f], .25)),
                       "valor_m2_p75": int(q([p["valor_m2"] for p in f], .75)), "valor_mediano": int(med([p["valor"] for p in f])), "area_mediana_m2": round(med([p["area_m2"] for p in f]))}
                      if len(f) >= 10 else {"n": len(f), "valor_m2_mediana": None, "nota": "menos de 10 ofertas: sin estadística"})
        e["ofertas"] = res; comunas.append(e)
    fs = lambda i: fuentes.get(i, (i, i, "", "", "", "", None, None))
    ofe_f = [fuentes[k] for k in fuentes if fuentes[k][2] == "ofertas"]
    data = {"meta": {"proyecto": "Cómo se vive una comuna: calidad de vida, seguridad percibida/registrada y ofertas de vivienda", "generado": C.now()[:10],
        "capas": {
          "calidad_de_vida": {"fuente": fs("ecv_2025")[1] + " (Alcaldía de Medellín, DAP)", "anio": 2025},
          "seguridad": {"fuente": fs("medata_hurtos")[1], "corte": fs("medata_hurtos")[6], "anio_referencia": ref,
              "metodo": f"Casos registrados en {ref} por comuna donde ocurrió el hecho, divididos por la población estimada de la ECV 2025 y expresados por 10.000 habitantes. Los casos sin comuna se excluyen.",
              "casos_sin_comuna": sin_comuna,
              "limites": ["Son denuncias/registros, no el delito real: hay subregistro que varía según el delito y el territorio.",
                          "La tasa por habitante exagera la exposición en zonas con mucha población flotante (centro, zonas comerciales).",
                          "La población es la estimada por la ECV 2025; si el año de referencia es otro, es una aproximación.",
                          "No es un ranking ni una medida de 'peligrosidad' de un barrio; es contexto territorial junto a la calidad de vida."]},
          "ofertas": {"fuente": "; ".join(f"{f[1]} (licencia: {f[4]})" for f in ofe_f) or "sin fuentes cargadas",
              "periodo": f"{min(fechas)} a {max(fechas)}" if fechas else "sin fechas", "n_total_original": con.execute("SELECT SUM(filas_leidas) FROM corrida WHERE paso='ingest_offers'").fetchone()[0],
              "n_validas": len(puntos), "n_excluidas": con.execute("SELECT SUM(filas_descartadas) FROM corrida WHERE paso='ingest_offers'").fetchone()[0],
              "criterios_limpieza": "Venta: valor >= $20 millones; valor por m² entre $500.000 y $25 millones; coherencia valor/área vs valor m² (±15 %, excepto fincas y lotes). Arriendo: canon mensual entre $200.000 y $30 millones; canon por m² entre $3.000 y $150.000. Todas: área >= 10 m²; ubicación dentro del Valle de Aburrá.",
              "ubicacion": "Las ofertas sin coordenadas se ubican en el centro de su barrio (precisión 'barrio'); la comuna siempre se asigna por coordenadas, nunca por lo que diga el documento.",
              "asignacion_comuna": "Por polígonos de comuna (ver capas.mapa).",
              "limites": ["Es una muestra de ofertas, no el mercado completo.", "Con menos de 10 ofertas no se calculan medianas."]},
          "mapa": {"nota": "Límites de comunas aproximados si no hay GeoJSON oficial en data/raw/geo (ver pipeline/build_geometry.py); no sirven para trámites ni linderos."}},
        "comunas_nombres": {str(k): v[1] for k, v in com.items()}},
        "ciudad": {"seguridad": ciudad_seg, "ecv": ciudad_ecv}, "comunas": comunas, "ofertas_puntos": puntos,
        "barrios": [{"k": r[0], "n": r[2], "lat": round(r[3], 5), "lon": round(r[4], 5), "c": r[1], "w": r[5]} for r in con.execute("SELECT nombre_norm,comuna,nombre,lat,lon,n FROM barrio_centroide ORDER BY nombre_norm")],
        "poligonos": {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"codigo": k}, "geometry": json.loads(v[7])} for k, v in com.items() if v[7]]},
        "ecv_indicadores": ind_meta, "ecv_temas": temas,
        "ecv_meta": {"fuente": fs("ecv_2025")[1], "anio": 2025, "reglas_calidad": {"n_minimo": 30}}}
    with open(out, "w", encoding="utf-8") as fh: json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"{out}: {len(comunas)} comunas, {len(puntos)} ofertas activas, año de referencia seguridad {ref}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=str(C.ROOT / "web" / "datos_mvp.json")); main(ap.parse_args().out)
