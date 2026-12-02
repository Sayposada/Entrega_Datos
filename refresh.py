"""Orquesta la actualización completa. Pensado para correr de forma programada (ver .github/workflows/refresh.yml).

Uso:  python -m pipeline.refresh [--solo ofertas|seguridad|ecv|geometria|sitio] [--sin-calidad]
Orden: ecv -> seguridad -> geometría -> barrios -> ofertas -> controles de calidad -> exportar sitio.
Los pasos de ofertas y seguridad se pueden repetir a diario/semanal sin tocar el resto.
"""
import argparse, subprocess, sys
PASOS = {"ecv": "pipeline.ingest_ecv", "seguridad": "pipeline.ingest_security", "geometria": "pipeline.build_geometry", "barrios": "pipeline.build_barrios",
         "ofertas": "pipeline.ingest_offers", "calidad": "pipeline.quality_checks", "sitio": "pipeline.build_site_data"}
ORDEN = ["ecv", "seguridad", "geometria", "barrios", "ofertas", "calidad", "sitio"]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--solo", choices=list(PASOS)); ap.add_argument("--sin-calidad", action="store_true"); a = ap.parse_args()
    for p in ([a.solo] if a.solo else ORDEN):
        if p == "calidad" and a.sin_calidad: continue
        print(f"\n== {p} =="); r = subprocess.run([sys.executable, "-m", PASOS[p]])
        if r.returncode:
            print(f"Paso '{p}' falló: se detiene sin publicar."); sys.exit(r.returncode)

if __name__ == "__main__": main()
