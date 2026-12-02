"""Definición de los 41 indicadores de calidad de vida (ECV 2025).

Cada fila: (id, tema, nombre, variable, unidad, función "bueno", descripción de "bueno", filtro opcional).
Las variables son las del Diccionario de Datos ECV 2025 (Alcaldía de Medellín, DAP).
Para agregar un indicador basta con agregar una fila aquí y volver a correr el pipeline.
"""
import numpy as np, pandas as pd

SPECIAL = {-88, -77, -98, -99}   # no aplica, otro, no sabe, no responde
GROUPS = ["Todos", "Estratos 1-2", "Estratos 3-4", "Estratos 5-6"]

def isin(vals): return lambda s: s.isin(vals).astype(float)
def ge(x): return lambda s: (s >= x).astype(float)

# (id, tema, nombre, variable, unidad, función de 'bueno', descripción de bueno, filtro opcional)
def isin(vals): return lambda s: s.isin(vals).astype(float)
def ge(x): return lambda s: (s>=x).astype(float)
SPEC=[
 # VIVIENDA Y SERVICIOS
 ("V01","Vivienda y servicios","Vivienda con materiales adecuados (paredes, techo y piso)","I.2+I.3+I.4","hogar",None,"Paredes de ladrillo/bloque/bahareque revocado o mejor; techo con teja o placa; piso de cemento pulido o mejor",None),
 ("V02","Vivienda y servicios","Hogares sin hacinamiento (máx. 3 personas por cuarto para dormir)","A.14 / (I.7+I.8)","hogar",None,"Personas del hogar ÷ cuartos para dormir ≤ 3",None),
 ("V03","Vivienda y servicios","Vivienda con alcantarillado","I.17","hogar",isin([1]),"1 = Sí",None),
 ("V04","Vivienda y servicios","Acueducto: calidad calificada como buena","I.15","hogar",isin([1]),"1 = Bueno (solo hogares con el servicio)",None),
 ("V05","Vivienda y servicios","Energía: calidad calificada como buena","I.11","hogar",isin([1]),"1 = Bueno (solo hogares con el servicio)",None),
 ("V06","Vivienda y servicios","Aseo (recolección): calidad calificada como buena","I.27","hogar",isin([1]),"1 = Bueno (solo hogares con el servicio)",None),
 ("V07","Vivienda y servicios","Vivienda con conexión a internet","I.30","hogar",isin([1]),"1 = Sí",None),
 ("V08","Vivienda y servicios","Vivienda con gas natural por red","I.23","hogar",isin([1]),"1 = Sí",None),
 ("V09","Vivienda y servicios","Energía sin suspensión por falta de ingresos","I.12","hogar",isin([2]),"2 = No suspendido (solo hogares con el servicio)",None),
 ("V10","Vivienda y servicios","Satisfacción con la vivienda (7 o más de 10)","I.35","hogar",ge(7),"Calificación ≥ 7 en escala 0-10",None),
 # ENTORNO
 ("E01","Entorno del barrio","Poca o ninguna contaminación del aire, humo y olores","P.1","hogar",isin([4,5]),"4 = Poca contaminación, 5 = Sin contaminación",None),
 ("E02","Entorno del barrio","Poca o ninguna contaminación de ríos y quebradas","P.2","hogar",isin([4,5]),"4-5 en escala 1-5",None),
 ("E03","Entorno del barrio","Poco ruido","P.3","hogar",isin([4,5]),"4-5 en escala 1-5",None),
 ("E04","Entorno del barrio","Pocas basuras y escombros en la calle","P.4","hogar",isin([4,5]),"4-5 en escala 1-5",None),
 ("E05","Entorno del barrio","Arborización buena o muy buena","P.6","hogar",isin([4,5]),"4 = Buena, 5 = Muy buena",None),
 ("E06","Entorno del barrio","Vías pavimentadas y señalizadas en buen estado","P.7","hogar",isin([4,5]),"4-5 en escala 1-5",None),
 ("E07","Entorno del barrio","Andenes y separadores en buen estado","P.8","hogar",isin([4,5]),"4-5 en escala 1-5",None),
 ("E08","Entorno del barrio","Sin riesgo percibido de inundación o deslizamiento","P.11","hogar",isin([2]),"2 = No",None),
 ("E09","Entorno del barrio","Satisfacción con el entorno (7 o más de 10)","P.12","hogar",ge(7),"Calificación ≥ 7",None),
 ("E10","Entorno del barrio","Satisfacción con áreas verdes y recreativas (7 o más)","P.13","hogar",ge(7),"Calificación ≥ 7",None),
 # MOVILIDAD
 ("M01","Movilidad","Estado de las vías de la zona (7 o más de 10)","Q.1","hogar",ge(7),"Calificación ≥ 7",None),
 ("M02","Movilidad","Cobertura del transporte público (7 o más de 10)","Q.2","hogar",ge(7),"Calificación ≥ 7",None),
 ("M03","Movilidad","Calidad del transporte público (7 o más de 10)","Q.3","hogar",ge(7),"Calificación ≥ 7",None),
 # SEGURIDAD
 ("S01","Seguridad","Sin delincuencia o vandalismo percibido en la zona","S.1","hogar",isin([2]),"2 = No",None),
 ("S02","Seguridad","Sin violencia de grupos delincuenciales organizados","S.3","hogar",isin([2]),"2 = No",None),
 ("S03","Seguridad","Se siente seguro caminando de noche en su zona","S.5","hogar",isin([1,2]),"1 = Muy seguro, 2 = Bastante seguro",None),
 ("S04","Seguridad","Confianza en la policía (7 o más de 10)","N.9","hogar",ge(7),"Calificación ≥ 7",None),
 ("S05","Seguridad","Libertad para moverse en la zona (7 o más de 10)","N.10","hogar",ge(7),"Calificación ≥ 7",None),
 # EDUCACIÓN
 ("D01","Educación","Personas de 5 años y más que saben leer y escribir","E.1","persona",isin([1]),"1 = Sí",lambda d: d['B.6']>=5),
 ("D02","Educación","Asistencia escolar de niños y jóvenes de 5 a 17 años","E.2","persona",isin([1]),"1 = Sí estudia actualmente",lambda d: d['B.6'].between(5,17)),
 ("D03","Educación","Adultos de 25 años y más con estudios tecnológicos, universitarios o posgrado","E.6","persona",isin([6,7,8,9,10]),"Último nivel: tecnológico, universidad, especialización, maestría o doctorado",lambda d: d['B.6']>=25),
 ("D04","Educación","Llega al centro educativo en 40 minutos o menos","E.5","persona",isin([1,2]),"1 = 0-20 min, 2 = 21-40 min",None),
 # SALUD
 ("H01","Salud","Salud general buena o muy buena","T.1","persona",isin([1,2]),"1 = Muy buena, 2 = Buena",None),
 ("H02","Salud","Facilidad de acceso al servicio de salud buena o muy buena","L.19","hogar",isin([4,5]),"4-5 en escala 1-5",None),
 ("H03","Salud","Calidad de los servicios de salud buena o muy buena","L.20","hogar",isin([4,5]),"4-5 en escala 1-5",None),
 # ECONOMÍA DEL HOGAR
 ("C01","Economía del hogar","Llega a fin de mes sin dificultad (7 o más de 10)","L.2","hogar",ge(7),"Calificación ≥ 7 (10 = sin dificultad)",None),
 ("C02","Economía del hogar","Sin retrasos en pago de servicios públicos por falta de ingresos","L.12","hogar",isin([2]),"2 = No",None),
 ("C03","Economía del hogar","Puede enfrentar un gasto imprevisto con recursos propios","L.16","hogar",isin([1]),"1 = Sí",None),
 ("C04","Economía del hogar","Sin preocupación de que se acaben los alimentos (30 días)","O.1","hogar",isin([2]),"2 = No",None),
 # BIENESTAR
 ("B01","Bienestar","Satisfacción con la vida (7 o más de 10)","R.3","hogar",ge(7),"Calificación ≥ 7",None),
 ("B02","Bienestar","Calidad de vida del hogar buena o muy buena","R.1","hogar",isin([4,5]),"4-5 en escala 1-5",None),
]

def prepare(df):
    """Agrega el grupo de estrato y construye la tabla de hogares (una fila por hogar)."""
    df = df.copy()
    df["estr_grp"] = pd.cut(df["A.10"], [0, 2, 4, 6], labels=GROUPS[1:])
    hog = df.groupby(["NoForm", "Hogar"], as_index=False).first()
    hog["rooms_sleep"] = hog["I.7"].clip(lower=0) + hog["I.8"].clip(lower=0)
    hog["persons_per_room"] = np.where(hog["rooms_sleep"] > 0, hog["A.14"] / hog["rooms_sleep"], np.inf)
    hog["mat_ok"] = ((hog["I.2"] >= 4) & (hog["I.3"] <= 3) & (hog["I.4"] >= 3)).astype(float)
    hog.loc[hog[["I.2", "I.3", "I.4"]].isna().any(axis=1), "mat_ok"] = np.nan
    hog["sin_hacin"] = (hog["persons_per_room"] <= 3).astype(float)
    hog.loc[hog["A.14"].isna() | hog["rooms_sleep"].isna(), "sin_hacin"] = np.nan
    return df, hog
