"""Arma el panel mensual de dengue + clima para los 4 municipios piloto.

Fuentes:
- Casos: SNIS (Ministerio de Salud de Bolivia), recopilados por terceros en
  github.com/mauforonda/vigilancia-epidemiologica, fijado a un commit.
  Referencial: no se ha cruzado contra un reporte oficial, y varios años
  vienen de la categoría "sospecha diagnóstica".
- Clima: NASA POWER (reanálisis), promedios mensuales en el punto de
  data/reference/municipios_ubicacion.csv.

Uso: python preparar_datos.py  ->  datos/panel_mensual.csv
"""

from __future__ import annotations

import csv
import io
import json
import subprocess
from pathlib import Path
from urllib.parse import urlencode

import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[2]
SALIDA = AQUI / "datos" / "panel_mensual.csv"
REPO = "mauforonda/vigilancia-epidemiologica"
COMMIT_FILE = AQUI / "datos" / "commit_snis.txt"

MUNICIPIOS = {
    "80202": "GUAYARAMERIN",
    "21501": "IXIAMAS",
    "21104": "PALOS BLANCOS",
    "21502": "SAN BUENAVENTURA",
}
ANIOS = range(2005, 2022)
CLIMA = {
    "T2M": "temp_media",
    "T2M_MIN": "temp_min",
    "T2M_MAX": "temp_max",
    "RH2M": "humedad",
    "PRECTOTCORR": "lluvia_mm_dia",
}


def bajar(url: str) -> bytes:
    # curl usa los certificados de Windows; urllib falla en algunas máquinas.
    return subprocess.run(
        ["curl", "-sfL", "-m", "90", "--retry", "2", url],
        check=True, capture_output=True,
    ).stdout


def commit_fuente() -> str:
    if COMMIT_FILE.exists():
        return COMMIT_FILE.read_text().strip()
    sha = json.loads(bajar(f"https://api.github.com/repos/{REPO}/commits/master"))["sha"]
    COMMIT_FILE.write_text(sha + "\n")
    return sha


def archivos_dengue(sha: str) -> list[str]:
    arbol = json.loads(bajar(f"https://api.github.com/repos/{REPO}/git/trees/{sha}?recursive=1"))
    if arbol.get("truncated"):
        raise RuntimeError("GitHub devolvió un listado incompleto")
    return sorted(
        x["path"] for x in arbol["tree"]
        if x["path"].startswith("datos/") and "dengue" in x["path"]
        and x["path"].endswith(".csv") and "mortalidad" not in x["path"]
    )


def casos(sha: str) -> pd.DataFrame:
    filas = []
    for ruta in archivos_dengue(sha):
        crudo = bajar(f"https://raw.githubusercontent.com/{REPO}/{sha}/{ruta}")
        try:
            texto = crudo.decode("utf-8")
        except UnicodeDecodeError:
            texto = crudo.decode("latin-1")
        for r in csv.DictReader(io.StringIO(texto)):
            if r["codigo_municipio"] in MUNICIPIOS:
                filas.append({
                    "municipio": MUNICIPIOS[r["codigo_municipio"]],
                    "mes": pd.Timestamp(r["mes"][:7] + "-01"),
                    "variable": r["variable"],
                    "casos": float(r["total"] or 0),
                })
    df = pd.DataFrame(filas)
    # En 2019 conviven dos sistemas. Serie principal: solo el nuevo (el que
    # continúa en 2020-2021). `casos_ambos` suma los dos, para sensibilidad.
    viejo_2019 = (df.mes.dt.year == 2019) & (df.variable == "dengue")
    ambos = df.groupby(["municipio", "mes"]).casos.sum().rename("casos_ambos")
    principal = df[~viejo_2019].groupby(["municipio", "mes"]).casos.sum()
    indice = pd.MultiIndex.from_product(
        [MUNICIPIOS.values(),
         pd.date_range(f"{ANIOS[0]}-01-01", f"{ANIOS[-1]}-12-01", freq="MS")],
        names=["municipio", "mes"],
    )
    # Mes sin fila = 0 casos (se comprobó que esos meses sí reportaron diarrea).
    return pd.concat([principal, ambos], axis=1).reindex(indice, fill_value=0).fillna(0).reset_index()


def clima() -> pd.DataFrame:
    ubic = pd.read_csv(RAIZ / "data" / "reference" / "municipios_ubicacion.csv", encoding="utf-8-sig")
    ubic = ubic[ubic.municipio.isin(MUNICIPIOS.values())]
    filas = []
    for u in ubic.itertuples():
        q = urlencode({
            "parameters": ",".join(CLIMA), "community": "AG", "format": "JSON",
            "latitude": u.latitud, "longitude": u.longitud,
            "start": ANIOS[0], "end": ANIOS[-1],
        }, safe=",")
        datos = json.loads(bajar(f"https://power.larc.nasa.gov/api/temporal/monthly/point?{q}"))
        series = datos["properties"]["parameter"]
        for anio in ANIOS:
            for m in range(1, 13):
                fila = {"municipio": u.municipio, "mes": pd.Timestamp(anio, m, 1)}
                for codigo, nombre in CLIMA.items():
                    valor = series[codigo][f"{anio}{m:02d}"]
                    if valor == -999:
                        raise ValueError(f"NASA POWER sin dato: {u.municipio} {anio}-{m} {codigo}")
                    fila[nombre] = valor
                filas.append(fila)
    return pd.DataFrame(filas)


if __name__ == "__main__":
    SALIDA.parent.mkdir(exist_ok=True)
    panel = casos(commit_fuente()).merge(clima(), on=["municipio", "mes"], validate="1:1")
    if len(panel) != len(MUNICIPIOS) * len(ANIOS) * 12:
        raise RuntimeError(f"Panel incompleto: {len(panel)} filas")
    panel.to_csv(SALIDA, index=False)
    print(f"{SALIDA.name}: {len(panel)} filas")
    print(panel.groupby("municipio")[["casos", "casos_ambos"]].sum().astype(int))
