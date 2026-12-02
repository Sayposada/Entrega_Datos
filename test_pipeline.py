import json, unittest, pathlib, shutil, tempfile, sqlite3
from pipeline import common as C
from pipeline.ingest_offers import validate, tipo_norm, fecha_iso
from pipeline import extract_docs as X
from adapters.json_extractor import inferir_operacion, inferir_tipo, inferir_area, id_estable

ROOT = pathlib.Path(__file__).resolve().parents[1]

class TestValidacionOfertas(unittest.TestCase):
    polys = {14: [[[-75.60, 6.18], [-75.54, 6.18], [-75.54, 6.24], [-75.60, 6.24], [-75.60, 6.18]]]}
    def base(self, **k):
        r = {"id_externo": "1", "tipo": "apartamento", "estado": "usado", "barrio": "x", "estrato": "5", "area": "80", "valor": "400000000", "vm2": "5000000", "lat": 6.21, "lon": -75.57, "fecha": "14-01-2022"}
        r.update(k); return r
    def test_valida(self):
        row, why = validate(self.base(), self.polys); self.assertIsNone(why); self.assertEqual(row["comuna"], 14); self.assertEqual(row["fecha"], "2022-01-14")
    def test_descarta_valor_bajo(self):
        self.assertEqual(validate(self.base(valor="73"), self.polys)[1], "valor < 20 millones")
    def test_descarta_incoherente(self):
        self.assertEqual(validate(self.base(vm2="9000000"), self.polys)[1], "valor/área no coincide con valor m²")
    def test_descarta_fuera_de_valle(self):
        self.assertEqual(validate(self.base(lat=4.6, lon=-74.1), self.polys)[1], "fuera del Valle de Aburrá")
    def test_tipos(self):
        self.assertEqual(tipo_norm("CASA"), "Casas"); self.assertEqual(tipo_norm(None), "Apartamentos")

class TestGeografia(unittest.TestCase):
    def test_punto_en_poligono(self):
        polys = TestValidacionOfertas.polys
        self.assertEqual(C.comuna_de(-75.57, 6.21, polys), 14)
        self.assertEqual(C.comuna_de(-74.0, 5.0, polys), 0)

class TestArriendoYBarrio(unittest.TestCase):
    polys = TestValidacionOfertas.polys
    def base(self, **k):
        r = {"id_externo": "a", "tipo": "apartamento", "area": "60", "valor": "2000000", "lat": None, "lon": None, "barrio": "El Poblado", "operacion": "arriendo"}
        r.update(k); return r
    bl = staticmethod(lambda n: (6.21, -75.57, 14) if n == "El Poblado" else None)
    def test_arriendo_valido_ubicado_por_barrio(self):
        row, why = validate(self.base(), self.polys, self.bl)
        self.assertIsNone(why); self.assertEqual(row["precision"], "barrio"); self.assertEqual(row["comuna"], 14); self.assertEqual(row["vm2"], round(2000000 / 60))
    def test_sin_ubicacion(self):
        self.assertIn("sin ubicación", validate(self.base(barrio="Nada"), self.polys, self.bl)[1])
    def test_canon_absurdo(self):
        self.assertEqual(validate(self.base(valor="50"), self.polys, self.bl)[1], "canon < $200.000")
        self.assertEqual(validate(self.base(valor="900000000"), self.polys, self.bl)[1], "canon > $30 millones")
    def test_precio_de_venta_marcado_arriendo_se_descarta(self):
        self.assertEqual(validate(self.base(valor="350000000"), self.polys, self.bl)[1], "canon > $30 millones")
    def test_operacion_desconocida(self):
        self.assertIn("operación", validate(self.base(operacion="permuta"), self.polys, self.bl)[1])

class TestExtractor(unittest.TestCase):
    def test_inferencias(self):
        self.assertEqual(inferir_operacion("Apartamento en arriendo, canon 1.5M"), "arriendo"); self.assertEqual(inferir_operacion("se vende casa"), "venta")
        self.assertEqual(inferir_tipo("Hermoso apartaestudio"), "apartamento"); self.assertEqual(inferir_area("de 68,5 m2 con balcón"), 68.5)
    def test_id_estable(self):
        a = {"titulo": "X", "barrio": "B", "direccion": "D", "precio_cop": 1, "operacion": "venta"}
        self.assertEqual(id_estable(a), id_estable(dict(a))); self.assertNotEqual(id_estable(a), id_estable({**a, "precio_cop": 2}))
    def test_limpia_telefonos_y_correos(self):
        s = X.limpiar("Llamar 300 123 4567 o a juan@x.co"); self.assertNotIn("4567", s); self.assertNotIn("@", s)
    def test_trozos_cubren_todo_el_texto(self):
        t = "\n".join(f"Oferta {i}: apartamento en barrio {i} precio {i*1000}" for i in range(2000))
        ps = X.trozos(t, 5000, 200); self.assertGreater(len(ps), 5)
        for i in (0, 777, 1999): self.assertTrue(any(f"Oferta {i}:" in p for p in ps))
    def test_modelo_simulado_sin_duplicar_por_solape(self):
        t = "\n".join(f"Oferta {i}" for i in range(3000))
        def falso(prompt):
            return json.dumps({"ofertas": [{"titulo": f"Oferta {i}", "precio_cop": 1, "barrio": "x"} for i in range(0, 3000, 500) if f"Oferta {i}\n" in prompt or prompt.endswith(f"Oferta {i}")]})
        r = X.desde_texto(t, llm=falso); self.assertEqual(len({o["titulo"] for o in r}), len(r))
    def test_tabla_mapea_columnas(self):
        import pandas as pd
        df = pd.DataFrame({"Ref": ["1"], "Negocio": ["Arriendo"], "Barrio": ["Castilla"], "Precio": [1500000], "Área (m²)": [55], "Contacto": ["Ana"]})
        ofertas, m = X.desde_tabla(df); self.assertEqual(m["precio_cop"], "Precio"); self.assertNotIn("Contacto", m.values())   # datos personales no se mapean
        self.assertNotIn("Ana", json.dumps(ofertas))

class TestBarrios(unittest.TestCase):
    def test_normalizacion(self):
        self.assertEqual(C.norm_barrio("BOMBONA # 1"), C.norm_barrio("Bombona No.1")); self.assertEqual(C.norm_barrio("Belén"), "belen")
    def test_lookup_de_la_base(self):
        f = C.barrio_lookup(C.connect())
        self.assertIsNotNone(f("Castilla")); self.assertIsNone(f("Barrio inexistente xyz"))
        lat, lon, com = f("El Poblado"); self.assertTrue(6.1 < lat < 6.4 and -75.7 < lon < -75.5)

class TestIntegracionInmobiliaria(unittest.TestCase):
    """Extrae el CSV ficticio, lo carga en una COPIA de la base y verifica que no toca la real."""
    def test_flujo(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); db = tmp / "t.sqlite"; shutil.copy(C.DB_PATH, db)
        old = C.DB_PATH; C.DB_PATH = db
        try:
            out = tmp / "e.json"; X.main([str(ROOT / "docs" / "ejemplos" / "inmobiliaria_ejemplo_FICTICIO.csv"), "--out", str(out)])
            d = json.load(open(out, encoding="utf-8")); self.assertEqual(len(d["ofertas"]), 8)
            from pipeline import ingest_offers as I
            con = C.connect(); polys = C.load_polygons(con); bl = C.barrio_lookup(con)
            from adapters.json_extractor import JsonExtractor
            res = [validate(r, polys, bl) for r in JsonExtractor().read(out)]
            ok = [r for r, w in res if r]; self.assertEqual(len(ok), 7)                      # 'Barrio Inventado' queda fuera
            self.assertTrue(all(r["precision"] == "barrio" and r["comuna"] for r in ok))
            self.assertEqual({r["operacion"] for r in ok}, {"venta", "arriendo"})
        finally: C.DB_PATH = old

class TestSalida(unittest.TestCase):
    """Comprueba el JSON que consume la página (se genera con `make all`)."""
    def setUp(self): self.d = json.load(open(ROOT / "web" / "datos_mvp.json", encoding="utf-8"))
    def test_cobertura(self): self.assertEqual(len(self.d["comunas"]), 21)
    def test_claves_para_la_pagina(self):
        c = self.d["comunas"][0]
        for k in ("indicadores", "por_estrato", "seguridad", "ofertas", "destaca_en", "por_mejorar"): self.assertIn(k, c)
        self.assertIn("tasa_total_x10mil", c["seguridad"])
    def test_no_hay_datos_de_victimas(self):
        txt = json.dumps(self.d).lower()
        for prohibido in ("estado_civil", "ocupacion", "nivel_academico", "discapacidad"): self.assertNotIn(prohibido, txt)
    def test_poligonos(self): self.assertEqual(len(self.d["poligonos"]["features"]), 21)

if __name__ == "__main__": unittest.main()
