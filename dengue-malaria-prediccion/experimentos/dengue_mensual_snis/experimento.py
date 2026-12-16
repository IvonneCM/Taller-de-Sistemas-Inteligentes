"""Experimento: predecir si el MES SIGUIENTE será de brote de dengue.

Protocolo (NFR-001, NFR-002; exploratorio, no toca el modelo de la app):
- Brote: casos > cuartil 3 del mismo mes en los 7 años anteriores, y >= 5 casos.
- Al cierre del mes t se predice el mes t+1 usando solo información hasta t.
- Desarrollo: 2012-2018. Hiperparámetros y umbrales se eligen con
  walk-forward por año (se valida 2015, 2016, 2017 y 2018).
- Prueba: 2019-2021, se evalúa una sola vez.
- Criterio fijado antes de correr: AutoML "funciona" si supera a la mejor
  regla simple en PR-AUC Y en F1 por al menos 0,02 en la prueba.

En 2019 conviven dos sistemas de registro. La serie principal suma ambos
(así coincide con lo reportado a la OPS, ver cruce_ops.py).

Uso: python experimento.py                    (serie principal)
     python experimento.py --solo-nuevo-2019  (sensibilidad: 2019 sin el sistema viejo)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import optuna
import pandas as pd
import shap
import xgboost as xgb
from sklearn import metrics as skm

AQUI = Path(__file__).resolve().parent
RES = AQUI / "resultados"
SEMILLA = 42
TRIALS = 60
ANIOS_CANAL = 7
MIN_CASOS = 5
INICIO, FIN_DESARROLLO = 2012, 2018
ANIOS_VALIDACION = [2015, 2016, 2017, 2018]
MARGEN = 0.02
GANADOR = "XGBoost sin AutoML"
CLIMA = ["temp_media", "temp_min", "temp_max", "humedad", "lluvia_mm_dia"]


def con_canal(panel: pd.DataFrame) -> pd.DataFrame:
    """Añade umbral del canal endémico (solo años anteriores) y la etiqueta."""
    df = panel.sort_values(["municipio", "mes"]).reset_index(drop=True).copy()
    previos = df.groupby(["municipio", df.mes.dt.month]).casos
    hist = pd.concat([previos.shift(k) for k in range(1, ANIOS_CANAL + 1)], axis=1)
    completo = hist.notna().all(axis=1)
    df["canal_q3"] = hist.quantile(0.75, axis=1).where(completo)
    df["canal_mediana"] = hist.median(axis=1).where(completo)
    brote = (df.casos > df.canal_q3) & (df.casos >= MIN_CASOS)
    df["brote"] = brote.astype(float).where(completo)
    return df


def construir(panel: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Una fila por (municipio, mes objetivo). Variables conocidas al cierre de t."""
    df = con_canal(panel)
    g = df.groupby("municipio")
    x = pd.DataFrame(index=df.index)
    for k in (1, 2, 3):
        x[f"casos_hace_{k}m"] = g.casos.shift(k)
    x["casos_suma_3m"] = g.casos.transform(lambda s: s.shift(1).rolling(3).sum())
    x["casos_suma_12m"] = g.casos.transform(lambda s: s.shift(1).rolling(12).sum())
    x["brote_mes_anterior"] = g.brote.shift(1)
    x["casos_vs_canal"] = g.casos.shift(1) / (g.canal_q3.shift(1) + 1)
    total_mes = df.groupby("mes").casos.transform("sum")
    x["casos_otros_municipios"] = (total_mes - df.casos).groupby(df.municipio).shift(1)
    for v in CLIMA:
        for k in (1, 2, 3):
            x[f"{v}_hace_{k}m"] = g[v].shift(k)
    x["lluvia_media_3m"] = g.lluvia_mm_dia.transform(lambda s: s.shift(1).rolling(3).mean())
    # Del mes objetivo solo se usa lo que ya se sabe de antemano.
    x["canal_q3_mes_objetivo"] = df.canal_q3
    x["canal_mediana_mes_objetivo"] = df.canal_mediana
    ang = 2 * np.pi * df.mes.dt.month / 12
    x["mes_sin"], x["mes_cos"] = np.sin(ang), np.cos(ang)
    for m in sorted(df.municipio.unique()):
        x[f"es_{m.lower().replace(' ', '_')}"] = (df.municipio == m).astype(float)
    cols = list(x.columns)
    datos = pd.concat([df[["municipio", "mes", "casos", "brote"]], x], axis=1)
    datos = datos[(datos.mes.dt.year >= INICIO) & datos.brote.notna()]
    return datos.reset_index(drop=True), cols


def modelo(params: dict) -> xgb.XGBClassifier:
    return xgb.XGBClassifier(
        **params, objective="binary:logistic", eval_metric="logloss",
        random_state=SEMILLA, n_jobs=1,
    )


def fuera_de_muestra(params, desarrollo, cols):
    """Predicciones walk-forward: cada año se predice entrenando con los anteriores."""
    y, p = [], []
    for anio in ANIOS_VALIDACION:
        tr = desarrollo[desarrollo.mes.dt.year < anio]
        va = desarrollo[desarrollo.mes.dt.year == anio]
        m = modelo(params).fit(tr[cols], tr.brote)
        y.append(va.brote.to_numpy())
        p.append(m.predict_proba(va[cols])[:, 1])
    return np.concatenate(y), np.concatenate(p)


def mejor_umbral(y: np.ndarray, score: np.ndarray) -> float:
    candidatos = np.unique(score)
    f1 = [skm.f1_score(y, score >= c, zero_division=0) for c in candidatos]
    return float(candidatos[int(np.argmax(f1))])


def evaluar(y, score, pred) -> dict:
    tn, fp, fn, tp = skm.confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "pr_auc": float(skm.average_precision_score(y, score)),
        "roc_auc": float(skm.roc_auc_score(y, score)),
        "f1": float(skm.f1_score(y, pred, zero_division=0)),
        "precision": float(skm.precision_score(y, pred, zero_division=0)),
        "recall": float(skm.recall_score(y, pred, zero_division=0)),
        "balanced_accuracy": float(skm.balanced_accuracy_score(y, pred)),
        "aciertos": int(tp), "falsas_alarmas": int(fp),
        "se_escaparon": int(fn), "tranquilos_bien": int(tn),
    }


def buscar(desarrollo, cols) -> dict:
    def objetivo(t: optuna.Trial) -> float:
        params = {
            "max_depth": t.suggest_int("max_depth", 1, 4),
            "n_estimators": t.suggest_int("n_estimators", 50, 300, step=25),
            "learning_rate": t.suggest_float("learning_rate", 0.01, 0.2, log=True),
            "min_child_weight": t.suggest_int("min_child_weight", 1, 10),
            "subsample": t.suggest_float("subsample", 0.6, 1.0),
            "colsample_bytree": t.suggest_float("colsample_bytree", 0.5, 1.0),
            "reg_lambda": t.suggest_float("reg_lambda", 0.5, 10, log=True),
            "reg_alpha": t.suggest_float("reg_alpha", 1e-3, 3, log=True),
            "gamma": t.suggest_float("gamma", 0, 3),
        }
        y, p = fuera_de_muestra(params, desarrollo, cols)
        return skm.average_precision_score(y, p)

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    estudio = optuna.create_study(
        direction="maximize", sampler=optuna.samplers.TPESampler(seed=SEMILLA))
    estudio.optimize(objetivo, n_trials=TRIALS)
    return estudio.best_params


def intervalo_diferencia(prueba, a, b, n=3000) -> dict:
    """IC 95 % de (a - b), remuestreando meses completos (los 4 municipios juntos)."""
    rng = np.random.default_rng(SEMILLA)
    meses = prueba.mes.unique()
    por_mes = {m: np.flatnonzero(prueba.mes.to_numpy() == m) for m in meses}
    y = prueba.brote.to_numpy()
    d_pr, d_f1 = [], []
    for _ in range(n):
        i = np.concatenate([por_mes[m] for m in rng.choice(meses, len(meses))])
        if y[i].min() == y[i].max():
            continue
        d_pr.append(skm.average_precision_score(y[i], a[0][i]) - skm.average_precision_score(y[i], b[0][i]))
        d_f1.append(skm.f1_score(y[i], a[1][i], zero_division=0) - skm.f1_score(y[i], b[1][i], zero_division=0))
    q = lambda v: [float(x) for x in np.percentile(v, [2.5, 97.5])]
    return {"pr_auc": q(d_pr), "f1": q(d_f1)}


def desglose(prueba: pd.DataFrame, pred: np.ndarray) -> dict:
    """Desempeño por municipio y según si el brote empieza o continúa."""
    def contar(mascara):
        y, p = prueba.brote.to_numpy()[mascara] == 1, pred[mascara]
        tp, fp, fn = int((y & p).sum()), int((~y & p).sum()), int((y & ~p).sum())
        return {
            "meses": int(mascara.sum()), "brotes": tp + fn, "detectados": tp,
            "se_escaparon": fn, "alertas": tp + fp, "falsas_alarmas": fp,
            "precision_pct": round(100 * tp / (tp + fp), 1) if tp + fp else None,
            "sensibilidad_pct": round(100 * tp / (tp + fn), 1) if tp + fn else None,
        }

    municipio = prueba.municipio.to_numpy()
    brote = prueba.brote.to_numpy() == 1
    venia = prueba.brote_mes_anterior.to_numpy() == 1

    def por_tipo(mascara):
        return {"brotes": int(mascara.sum()), "detectados": int((mascara & pred).sum())}

    return {
        "por_municipio": {m: contar(municipio == m) for m in sorted(set(municipio))},
        "brotes_que_empiezan": por_tipo(brote & ~venia),
        "brotes_que_continuan": por_tipo(brote & venia),
    }


def correr(panel: pd.DataFrame, sufijo: str) -> dict:
    datos, cols = construir(panel)
    des = datos[datos.mes.dt.year <= FIN_DESARROLLO]
    pru = datos[datos.mes.dt.year > FIN_DESARROLLO].reset_index(drop=True)
    y = pru.brote.to_numpy()
    val = des[des.mes.dt.year.isin(ANIOS_VALIDACION)]
    y_val = val.brote.to_numpy()

    salida: dict = {}

    def registrar(nombre, score, umbral):
        pred = score >= umbral
        salida[nombre] = (score, pred, umbral)

    registrar("Regla: hubo brote el mes pasado", pru.brote_mes_anterior.to_numpy(), 0.5)
    registrar("Regla: casos recientes", pru.casos_hace_1m.to_numpy(),
              mejor_umbral(y_val, val.casos_hace_1m.to_numpy()))
    registrar("Regla: casos recientes vs canal", pru.casos_vs_canal.to_numpy(),
              mejor_umbral(y_val, val.casos_vs_canal.to_numpy()))

    base = {"max_depth": 3, "n_estimators": 150, "learning_rate": 0.05}
    mejores = buscar(des, cols)
    modelos = {}
    for nombre, params in (("XGBoost sin AutoML", base), ("XGBoost con AutoML", mejores)):
        yv, pv = fuera_de_muestra(params, des, cols)
        m = modelo(params).fit(des[cols], des.brote)
        modelos[nombre] = m
        registrar(nombre, m.predict_proba(pru[cols])[:, 1], mejor_umbral(yv, pv))

    tabla = {k: {**evaluar(y, s, p), "umbral": u} for k, (s, p, u) in salida.items()}
    reglas = [k for k in tabla if k.startswith("Regla")]
    r_pr = max(reglas, key=lambda k: tabla[k]["pr_auc"])
    r_f1 = max(reglas, key=lambda k: tabla[k]["f1"])
    auto = tabla["XGBoost con AutoML"]
    funciona = (auto["pr_auc"] >= tabla[r_pr]["pr_auc"] + MARGEN
                and auto["f1"] >= tabla[r_f1]["f1"] + MARGEN)
    a = salida["XGBoost con AutoML"]
    resumen = {
        "filas_desarrollo": len(des), "brotes_desarrollo": int(des.brote.sum()),
        "filas_prueba": len(pru), "brotes_prueba": int(y.sum()),
        "variables": len(cols), "mejores_hiperparametros": mejores,
        "modelos": tabla,
        "mejor_regla_pr_auc": r_pr, "mejor_regla_f1": r_f1,
        "cumple_criterio": bool(funciona),
        "ic95_automl_menos_regla_pr": intervalo_diferencia(pru, a, salida[r_pr])["pr_auc"],
        "ic95_automl_menos_regla_f1": intervalo_diferencia(pru, a, salida[r_f1])["f1"],
        "ic95_sin_automl_menos_regla_pr": intervalo_diferencia(
            pru, salida["XGBoost sin AutoML"], salida[r_pr])["pr_auc"],
        "ic95_sin_automl_menos_regla_f1": intervalo_diferencia(
            pru, salida["XGBoost sin AutoML"], salida[r_f1])["f1"],
    }
    resumen["desglose"] = {k: desglose(pru, p) for k, (_, p, _) in salida.items()}
    RES.mkdir(exist_ok=True)
    (RES / f"metricas{sufijo}.json").write_text(
        json.dumps(resumen, indent=2, ensure_ascii=False), encoding="utf-8")

    if not sufijo:
        ganador = modelos[GANADOR]
        sv = shap.TreeExplainer(ganador)(pru[cols])
        margen = ganador.predict(pru[cols], output_margin=True)
        error = np.abs(sv.base_values + sv.values.sum(axis=1) - margen).max()
        if error > 1e-3:
            raise RuntimeError(f"SHAP no es aditivo: error {error}")
        shap.summary_plot(sv.values, pru[cols], max_display=15, show=False)
        plt.title(f"Qué usa el modelo ganador: {GANADOR} (SHAP, 2019-2021)")
        plt.tight_layout()
        plt.savefig(RES / "shap.png", dpi=130)
        plt.close()

        fig, ax = plt.subplots(figsize=(8, 5.5))
        for nombre, (s, _, _) in salida.items():
            if nombre == "Regla: hubo brote el mes pasado":
                continue
            pr, rc, _ = skm.precision_recall_curve(y, s)
            ax.plot(rc, pr, label=f"{nombre} ({tabla[nombre]['pr_auc']:.2f})")
        ax.axhline(y.mean(), color="gray", ls=":", label=f"Azar ({y.mean():.2f})")
        ax.set(xlabel="Recall (brotes detectados)", ylabel="Precisión (alertas correctas)",
               title="Precisión y recall en 2019-2021 (PR-AUC entre paréntesis)", ylim=(0, 1.02))
        ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(RES / "precision_recall.png", dpi=130)
        plt.close(fig)
    return resumen


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--solo-nuevo-2019", action="store_true")
    args = ap.parse_args()
    panel = pd.read_csv(AQUI / "datos" / "panel_mensual.csv", parse_dates=["mes"])
    if not args.solo_nuevo_2019:
        panel["casos"] = panel.casos_ambos
    r = correr(panel, "_solo_nuevo_2019" if args.solo_nuevo_2019 else "")
    print(f"desarrollo: {r['filas_desarrollo']} filas, {r['brotes_desarrollo']} brotes")
    print(f"prueba:     {r['filas_prueba']} filas, {r['brotes_prueba']} brotes\n")
    t = pd.DataFrame(r["modelos"]).T[
        ["pr_auc", "roc_auc", "f1", "precision", "recall", "aciertos", "falsas_alarmas", "se_escaparon"]]
    print(t.astype(float).round(3).to_string())
    print("\ncumple el criterio:", r["cumple_criterio"])
    print("IC95 AutoML - mejor regla, PR-AUC:", np.round(r["ic95_automl_menos_regla_pr"], 3), r["mejor_regla_pr_auc"])
    print("IC95 AutoML - mejor regla, F1:    ", np.round(r["ic95_automl_menos_regla_f1"], 3), r["mejor_regla_f1"])
    print("IC95 sin AutoML - mejor regla, PR-AUC:", np.round(r["ic95_sin_automl_menos_regla_pr"], 3))
    print("IC95 sin AutoML - mejor regla, F1:    ", np.round(r["ic95_sin_automl_menos_regla_f1"], 3))
    d = r["desglose"][GANADOR]
    print(f"\n{GANADOR}, por municipio:")
    print(pd.DataFrame(d["por_municipio"]).T.to_string())
    for k, v in r["desglose"].items():
        e, c = v["brotes_que_empiezan"], v["brotes_que_continuan"]
        print(f"{k:34s} empiezan {e['detectados']:2d}/{e['brotes']}   continúan {c['detectados']:2d}/{c['brotes']}")
