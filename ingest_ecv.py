"""Carga la ECV 2025: indicadores ponderados por comuna/corregimiento -> tablas comuna, ecv_indicador, ecv_resultado.

Uso:  python -m pipeline.ingest_ecv [--xlsx RUTA] [--dic RUTA]
Reglas: factor FEH para hogares y FEP para personas; se excluyen -88/-77/-98/-99; n mínimo 30;
margen de error al 95 % aproximado con muestreo aleatorio simple (como declara la ficha técnica).
"""
import argparse, math, warnings, pathlib
import numpy as np, pandas as pd
from . import common as C
from .ecv_spec import SPEC, GROUPS, SPECIAL, prepare
warnings.filterwarnings("ignore")
MIN_N = 30
ANIO = 2025

def read_dictionary(path):
    v = pd.read_excel(path, sheet_name="Variables", header=None)
    h = v.index[v[1] == "Variable"][0]
    vars_ = v.iloc[h + 1:, 1:5].copy(); vars_.columns = ["var", "pos", "etiqueta", "nivel"]
    vars_ = vars_.dropna(subset=["var"]).reset_index(drop=True)
    va = pd.read_excel(path, sheet_name="Valores", header=None)
    h = va.index[va[1] == "Valor"][0]
    va = va.iloc[h + 1:, 1:4]; va.columns = ["var", "valor", "etiqueta"]
    va["var"] = va["var"].ffill(); va = va.dropna(subset=["valor"]).reset_index(drop=True)
    return vars_, va

def cell(d, w, area):
    x = d if area == 0 else d[d["A.7"] == area]
    n = len(x)
    if n == 0: return None, 0, None
    p = float((x["_g"] * x[w]).sum() / x[w].sum())
    return p, n, 1.96 * math.sqrt(max(p * (1 - p), 1e-9) / n)

def compute(df, hog, areas):
    rows = []
    for (iid, tema, nom, var, unit, fn, bueno, filt) in SPEC:
        base, w = (hog, "FEH") if unit == "hogar" else (df, "FEP")
        d = base if filt is None else base[filt(base)]
        if iid == "V01": good = d["mat_ok"]; valid = good.notna()
        elif iid == "V02": good = d["sin_hacin"]; valid = good.notna()
        else:
            s = d[var]; valid = s.notna() & ~s.isin(SPECIAL); good = fn(s)
        d = d.assign(_g=good.where(valid))[valid]
        for g in GROUPS:
            dd = d if g == "Todos" else d[d["estr_grp"] == g]
            for a in [0] + list(areas):
                p, n, moe = cell(dd, w, a)
                if p is None or n < MIN_N:
                    rows.append((iid, a, g, ANIO, None, n, None, "insuficiente"))
                else:
                    rows.append((iid, a, g, ANIO, round(p * 100, 1), n, round(moe * 100, 1), "media" if n < 100 else "alta"))
    return rows

def main(xlsx, dic):
    t0 = C.now()
    vars_, va = read_dictionary(dic)
    lab = dict(zip(vars_["var"], vars_["etiqueta"]))
    q = lambda v: lab[v].split(":", 1)[-1].strip() if v in lab else v
    names = {int(x): l for x, l in zip(va[va["var"] == "A.7"].valor, va[va["var"] == "A.7"].etiqueta)}
    df = pd.read_excel(xlsx, sheet_name="ECV_2025")
    df, hog = prepare(df)
    areas = sorted(int(a) for a in df["A.7"].dropna().unique())
    con = C.connect()
    C.register_source(con, "ecv_2025", fecha_corte=str(ANIO))
    for a in areas:
        f, h = df[df["A.7"] == a], hog[hog["A.7"] == a]
        nm = names[a].title() if names[a].isupper() else names[a]
        con.execute("""INSERT INTO comuna(codigo,nombre,tipo,hogares_muestra,personas_muestra,hogares_estimados,personas_estimadas)
            VALUES(?,?,?,?,?,?,?) ON CONFLICT(codigo) DO UPDATE SET nombre=excluded.nombre,tipo=excluded.tipo,
            hogares_muestra=excluded.hogares_muestra,personas_muestra=excluded.personas_muestra,
            hogares_estimados=excluded.hogares_estimados,personas_estimadas=excluded.personas_estimadas""",
            (a, nm, "Comuna" if a <= 16 else "Corregimiento", len(h), len(f), int(round(h["FEH"].sum(), -2)), int(round(f["FEP"].sum(), -2))))
    for (iid, tema, nom, var, unit, fn, bueno, filt) in SPEC:
        pregs = ([q("I.2"), q("I.3"), q("I.4")] if iid == "V01" else [q("A.14"), q("I.7"), q("I.8")] if iid == "V02" else [q(var)])
        con.execute("""INSERT INTO ecv_indicador VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET tema=excluded.tema,
            nombre=excluded.nombre, variables=excluded.variables, unidad_de_analisis=excluded.unidad_de_analisis,
            cuenta_como_bueno=excluded.cuenta_como_bueno, preguntas=excluded.preguntas""",
            (iid, tema, nom, var, unit, bueno, " | ".join(pregs)))
    rows = compute(df, hog, areas)
    con.execute("DELETE FROM ecv_resultado WHERE anio=?", (ANIO,))
    con.executemany("INSERT INTO ecv_resultado VALUES(?,?,?,?,?,?,?,?)", rows)
    ins = sum(1 for r in rows if r[7] == "insuficiente")
    C.log_run(con, "ingest_ecv", "ecv_2025", len(df), len(rows) - ins, ins, f"{len(areas)} áreas, {len(SPEC)} indicadores", inicio=t0)
    con.commit(); print(f"ECV {ANIO}: {len(areas)} áreas, {len(SPEC)} indicadores, {len(rows)} celdas ({ins} con n<{MIN_N})")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", default=str(C.ROOT / "data/raw/ecv/ECV_2025.xlsx"))
    ap.add_argument("--dic", default=str(C.ROOT / "data/raw/ecv/Diccionario-de-Datos-2025.xlsx"))
    a = ap.parse_args(); main(a.xlsx, a.dic)
