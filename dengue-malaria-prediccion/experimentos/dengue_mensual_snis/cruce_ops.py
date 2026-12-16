"""Cruza los casos anuales del SNIS con lo reportado por Bolivia a la OPS.

Compara Beni y La Paz (donde están los 4 municipios piloto), 2014-2021, contra
la serie por departamento de OpenDengue V1.4 (fuente OPS/OMS). Descarga unos
55 MB a una carpeta temporal.

Uso: python cruce_ops.py  ->  resultados/cruce_ops.csv
"""

from __future__ import annotations

import csv
import io
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path

import pandas as pd

from preparar_datos import COMMIT_FILE, REPO, archivos_dengue, bajar

SALIDA = Path(__file__).resolve().parent / "resultados" / "cruce_ops.csv"
OPENDENGUE = ("https://github.com/OpenDengue/master-repo/raw/main/data/releases/"
              "V1.4/Spatial_extract_V1_4.zip")
DEPARTAMENTOS = {"8": "BENI", "2": "LA PAZ"}
ANIOS = range(2014, 2022)


def snis() -> dict:
    total: dict = defaultdict(float)
    sha = COMMIT_FILE.read_text().strip()
    for ruta in archivos_dengue(sha):
        if not ANIOS[0] <= int(ruta[6:10]) <= ANIOS[-1]:
            continue
        crudo = bajar(f"https://raw.githubusercontent.com/{REPO}/{sha}/{ruta}")
        try:
            texto = crudo.decode("utf-8")
        except UnicodeDecodeError:
            texto = crudo.decode("latin-1")
        for r in csv.DictReader(io.StringIO(texto)):
            codigo = r["codigo_municipio"]
            if len(codigo) == 5 and codigo[0] in DEPARTAMENTOS:
                total[DEPARTAMENTOS[codigo[0]], int(r["mes"][:4])] += float(r["total"] or 0)
    return total


def ops() -> dict:
    total: dict = defaultdict(float)
    with tempfile.TemporaryFile() as f:
        f.write(bajar(OPENDENGUE))
        with zipfile.ZipFile(f) as z, z.open("Spatial_extract_V1_4.csv") as crudo:
            for r in csv.DictReader(io.TextIOWrapper(crudo, encoding="utf-8", errors="replace")):
                if (r["adm_0_name"].upper().startswith("BOLIVIA")
                        and r["UUID"].startswith("WHOPAHO-BOL-2014") and r["S_res"] == "Admin1"):
                    clave = r["adm_1_name"].upper(), int(r["calendar_start_date"][:4])
                    total[clave] += float(r["dengue_total"] or 0)
    return total


if __name__ == "__main__":
    a, b = snis(), ops()
    filas = [{
        "departamento": d, "anio": y, "snis": int(a[d, y]), "ops": int(b[d, y]),
        "diferencia_pct": round(100 * (a[d, y] - b[d, y]) / b[d, y], 1),
    } for d in DEPARTAMENTOS.values() for y in ANIOS]
    df = pd.DataFrame(filas)
    df.to_csv(SALIDA, index=False)
    print(df.to_string(index=False))
