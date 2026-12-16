"""Exporta las predicciones 2019-2021 del modelo ganador para la app (TASK-050).

Uso: python exportar_app.py  ->  app/ml/artifacts/validacion_mensual_dengue.json

Reentrena de forma determinista y solo escribe si los conteos coinciden con
resultados/metricas.json, que es de donde salen las cifras del reporte.
"""

from __future__ import annotations

import json

import pandas as pd

import experimento as ex

SALIDA = ex.AQUI.parents[1] / "app" / "ml" / "artifacts" / "validacion_mensual_dengue.json"
PARAMS = {"max_depth": 3, "n_estimators": 150, "learning_rate": 0.05}


def main() -> None:
    panel = pd.read_csv(ex.AQUI / "datos" / "panel_mensual.csv", parse_dates=["mes"])
    panel["casos"] = panel.casos_ambos
    datos, cols = ex.construir(panel)
    desarrollo = datos[datos.mes.dt.year <= ex.FIN_DESARROLLO]
    prueba = datos[datos.mes.dt.year > ex.FIN_DESARROLLO]

    y_val, p_val = ex.fuera_de_muestra(PARAMS, desarrollo, cols)
    umbral = ex.mejor_umbral(y_val, p_val)
    modelo = ex.modelo(PARAMS).fit(desarrollo[cols], desarrollo.brote)
    prob = modelo.predict_proba(prueba[cols])[:, 1]

    filas = [{
        "municipio": f.municipio,
        "mes": f.mes.strftime("%Y-%m"),
        "probabilidad_pct": round(float(p) * 100, 1),
        "alerta": bool(p >= umbral),
        "brote": bool(f.brote),
        "casos": int(f.casos),
        "limite_normal": round(float(f.canal_q3_mes_objetivo), 1),
    } for f, p in zip(prueba.itertuples(), prob)]

    esperado = json.loads((ex.RES / "metricas.json").read_text(encoding="utf-8"))["modelos"][ex.GANADOR]
    obtenido = {
        "aciertos": sum(f["alerta"] and f["brote"] for f in filas),
        "falsas_alarmas": sum(f["alerta"] and not f["brote"] for f in filas),
        "se_escaparon": sum(f["brote"] and not f["alerta"] for f in filas),
    }
    for clave, valor in obtenido.items():
        if valor != esperado[clave]:
            raise SystemExit(f"No coincide con metricas.json: {clave} = {valor}, se esperaba {esperado[clave]}")

    salida = {
        "modelo": "XGBoost mensual (dengue)",
        "enfermedad": "dengue",
        "umbral_alerta_pct": round(umbral * 100, 1),
        "definicion_brote": ("Más casos que el cuartil 3 de ese mismo mes en los 7 años "
                             "anteriores, y al menos 5 casos."),
        "fuente": "SNIS (casos reportados, incluye sospechosos) y NASA POWER (clima).",
        "predicciones": filas,
    }
    SALIDA.write_text(json.dumps(salida, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{SALIDA.name}: {len(filas)} filas, {obtenido}")


if __name__ == "__main__":
    main()
