"""TASK-049 / NFR-001, NFR-002: AutoML (Optuna) sobre el baseline XGBoost.

Busca hiperparametros de XGBoost y el umbral de decision para cada horizonte
(t+3 y t+4) SIN romper el protocolo de TASK-012:

* La validacion sigue siendo walk-forward por fecha (`particiones_walk_forward`);
  nunca se mezcla futuro en train ni se usa una division aleatoria.
* Los origenes se separan en dos grupos disjuntos: de BUSQUEDA (Optuna elige
  hiperparametros y umbral) y de RESERVA (solo se evalua, una vez). Las
  metricas que se reportan y la decision de promover salen SOLO de la reserva.
  Optimizar y reportar sobre los mismos origenes seria sobreajuste (ver el
  experimento C de `docs/resultados_experimentales.md`).
* El ganador sigue siendo un XGBoost guardado como `Booster` JSON (version
  `v2`), de modo que `cargar_artefacto`, `prediccion.py` y SHAP
  (`explicabilidad.py`, `shap.TreeExplainer`) funcionan sin cambios.

La version `v2` solo reemplaza a `v1` si cumple los criterios de
`decidir_promocion`; en caso contrario queda documentada como intento y
`entrenamiento.MODEL_VERSION` no se modifica.

Las metricas son exploratorias (13 semanas, 2-4 origenes) y no validan
NFR-001 ni NFR-002.

Uso:
    python -m app.ml.automl --todos
    python -m app.ml.automl --todos --guardar
    python -m app.ml.automl --horizonte 3 --n-trials 60 --guardar
"""

from __future__ import annotations

import argparse
import platform
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.metrics import average_precision_score, balanced_accuracy_score
from xgboost import XGBClassifier

from app.ml.entrenamiento import (
    ADVERTENCIAS,
    ARTIFACTS_DIR,
    ENFERMEDAD,
    HIPERPARAMETROS,
    HORIZONTES,
    UMBRAL_PROBABILIDAD,
    Particion,
    _columna_casos_recientes,
    calcular_metricas,
    construir_etiqueta,
    guardar_artefacto,
    particiones_walk_forward,
)
from app.ml.features import DATASET_DENGUE, ResultadoFeatures, cargar_features

VERSION_AUTOML = "v2"
N_TRIALS = 40
SEMILLA = 42
# Mejora minima exigida (en puntos de metrica) para promover v2 sobre v1 y la
# regla simple. Con 56-112 predicciones, diferencias menores son ruido.
MARGEN_MEJORA = 0.02
# Minimo de positivos en la reserva para que una comparacion cuente: con menos,
# ROC-AUC/PR-AUC dependen de uno o dos casos y no son evidencia.
MIN_POSITIVOS_RESERVA = 10
UMBRALES_CANDIDATOS = tuple(
    float(u) for u in np.round(np.arange(0.10, 0.901, 0.05), 2)
)

ADVERTENCIAS_AUTOML = (
    "Los hiperparametros y el umbral se eligieron en los origenes de busqueda; "
    "las metricas de `reserva` usan origenes distintos y son pocas "
    "predicciones: no demuestran generalizacion.",
    "El umbral de decision del modelo NO lo usa prediccion.py: los niveles de "
    "riesgo salen de bandas fijas y las alertas del umbral de la base de "
    "datos. Afecta solo a las metricas de clasificacion de este informe.",
    "Un resultado mejor en la reserva con 56-112 predicciones puede ser azar.",
)


def dividir_origenes(
    particiones: list[Particion],
) -> tuple[list[Particion], list[Particion]]:
    """Separa origenes cronologicos en (busqueda, reserva), disjuntos.

    La reserva son los origenes mas recientes (la mitad, redondeando hacia
    abajo): t+3 con 4 origenes -> 2 y 2; t+4 con 2 origenes -> 1 y 1.
    """
    if len(particiones) < 2:
        raise ValueError(
            "Se necesitan al menos 2 origenes para separar busqueda y reserva."
        )
    n_reserva = len(particiones) // 2
    corte = len(particiones) - n_reserva
    return particiones[:corte], particiones[corte:]


def _construir_modelo(parametros: dict) -> XGBClassifier:
    return XGBClassifier(**{**HIPERPARAMETROS, **parametros})


def espacio_busqueda(trial) -> dict:
    """Espacio chico y regularizado (pocos datos: evitar modelos flexibles)."""
    return {
        "n_estimators": trial.suggest_int("n_estimators", 50, 300, step=50),
        "max_depth": trial.suggest_int("max_depth", 1, 4),
        "learning_rate": trial.suggest_float(
            "learning_rate", 0.01, 0.2, log=True
        ),
        "subsample": trial.suggest_float("subsample", 0.5, 1.0),
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.4, 1.0),
        "min_child_weight": trial.suggest_int("min_child_weight", 1, 10),
        "reg_lambda": trial.suggest_float("reg_lambda", 1.0, 20.0, log=True),
        "reg_alpha": trial.suggest_float("reg_alpha", 1e-3, 5.0, log=True),
        "gamma": trial.suggest_float("gamma", 0.0, 2.0),
    }


def _correr_origenes(
    resultado: ResultadoFeatures,
    etiqueta: pd.Series,
    particiones: list[Particion],
    parametros: dict,
) -> dict:
    """Entrena un modelo por origen (solo con su train) y predice su test."""
    y_todos, p_todos, regla, mayoria = [], [], [], []
    for particion in particiones:
        X_train = resultado.features.loc[particion.train]
        y_train = etiqueta.loc[particion.train]
        X_test = resultado.features.loc[particion.test]
        y_test = etiqueta.loc[particion.test]

        modelo = _construir_modelo(parametros)
        modelo.fit(X_train, y_train)

        columna = _columna_casos_recientes(X_test)
        if columna is None:
            raise ValueError("Falta la columna de casos recientes (baseline).")
        y_todos.append(y_test.to_numpy(dtype=int))
        p_todos.append(modelo.predict_proba(X_test)[:, 1])
        regla.append(X_test[columna].fillna(0).gt(0).astype(float).to_numpy())
        mayoria.append(np.full(len(y_test), float(y_train.mean())))
    return {
        "y": np.concatenate(y_todos),
        "p": np.concatenate(p_todos),
        "regla": np.concatenate(regla),
        "mayoria": np.concatenate(mayoria),
        "origenes": [p.origen.date().isoformat() for p in particiones],
    }


def elegir_umbral(
    y_true: np.ndarray,
    probabilidad: np.ndarray,
    candidatos: tuple[float, ...] = UMBRALES_CANDIDATOS,
) -> float:
    """Umbral que maximiza la balanced accuracy (robusta a la prevalencia).

    En empate se prefiere el mas cercano a 0.5 (el menos extremo). Si solo hay
    una clase, la balanced accuracy no esta definida y se devuelve 0.5.
    """
    y = np.asarray(y_true, dtype=int)
    p = np.asarray(probabilidad, dtype=float)
    if y.min() == y.max():
        return UMBRAL_PROBABILIDAD
    mejor, mejor_valor = UMBRAL_PROBABILIDAD, -1.0
    for umbral in candidatos:
        valor = balanced_accuracy_score(y, (p >= umbral).astype(int))
        mejor_cercano = abs(umbral - 0.5) < abs(mejor - 0.5)
        if valor > mejor_valor + 1e-12 or (
            abs(valor - mejor_valor) <= 1e-12 and mejor_cercano
        ):
            mejor, mejor_valor = umbral, valor
    return float(mejor)


def buscar_hiperparametros(
    resultado: ResultadoFeatures,
    etiqueta: pd.Series,
    busqueda: list[Particion],
    *,
    n_trials: int = N_TRIALS,
    semilla: int = SEMILLA,
):
    """Optuna (TPE, semilla fija) maximizando PR-AUC agrupada en busqueda."""
    import optuna

    optuna.logging.set_verbosity(optuna.logging.WARNING)

    def objetivo(trial) -> float:
        corrida = _correr_origenes(
            resultado, etiqueta, busqueda, espacio_busqueda(trial)
        )
        return float(average_precision_score(corrida["y"], corrida["p"]))

    estudio = optuna.create_study(
        direction="maximize",
        sampler=optuna.samplers.TPESampler(seed=semilla),
    )
    estudio.optimize(objetivo, n_trials=n_trials)
    return estudio


def _limpiar(parametros: dict) -> dict:
    """Tipos nativos de Python (JSON) para los hiperparametros."""
    return {
        clave: (int(v) if isinstance(v, (int, np.integer)) else float(v))
        for clave, v in parametros.items()
    }


def decidir_promocion(
    v1: dict,
    v2_umbral: dict,
    regla: dict,
    *,
    margen: float = MARGEN_MEJORA,
    min_positivos: int = MIN_POSITIVOS_RESERVA,
) -> dict:
    """Aplica los criterios de promocion sobre metricas de la RESERVA.

    v2 se promueve solo si la reserva tiene suficientes positivos y, con
    margen, supera a v1 en ROC-AUC y PR-AUC y su balanced accuracy (con el
    umbral elegido en busqueda) supera a la de la regla simple de casos
    recientes. Una metrica no definida no cuenta.
    """

    def supera(a, b) -> bool:
        return a is not None and b is not None and a >= b + margen

    criterios = {
        "reserva_con_positivos_suficientes": (
            v2_umbral["positivos"] >= min_positivos
        ),
        "roc_auc_supera_v1": supera(v2_umbral["roc_auc"], v1["roc_auc"]),
        "pr_auc_supera_v1": supera(v2_umbral["pr_auc"], v1["pr_auc"]),
        "balanced_accuracy_supera_regla": supera(
            v2_umbral["balanced_accuracy"], regla["balanced_accuracy"]
        ),
    }
    return {
        "margen": margen,
        "min_positivos_reserva": min_positivos,
        "criterios": criterios,
        "promover": all(criterios.values()),
    }


def ejecutar_automl(
    resultado: ResultadoFeatures,
    horizonte: int,
    *,
    n_trials: int = N_TRIALS,
    guardar: bool = False,
    directorio: Path = ARTIFACTS_DIR,
) -> dict:
    """Busca, evalua en la reserva, entrena el modelo final y decide."""
    etiqueta = construir_etiqueta(resultado, horizonte)
    particiones = particiones_walk_forward(resultado, horizonte)
    busqueda, reserva = dividir_origenes(particiones)

    estudio = buscar_hiperparametros(
        resultado, etiqueta, busqueda, n_trials=n_trials
    )
    mejores = _limpiar(estudio.best_params)

    # Umbral elegido solo con predicciones de los origenes de busqueda.
    busq_v2 = _correr_origenes(resultado, etiqueta, busqueda, mejores)
    umbral_v2 = elegir_umbral(busq_v2["y"], busq_v2["p"])
    busq_v1 = _correr_origenes(resultado, etiqueta, busqueda, {})
    umbral_v1 = elegir_umbral(busq_v1["y"], busq_v1["p"])

    # Reserva: se evalua una sola vez, sin tocar nada de lo anterior.
    res_v2 = _correr_origenes(resultado, etiqueta, reserva, mejores)
    res_v1 = _correr_origenes(resultado, etiqueta, reserva, {})
    y = res_v2["y"]

    m_v1 = calcular_metricas(y, res_v1["p"], umbral=UMBRAL_PROBABILIDAD)
    m_v1_umbral = calcular_metricas(y, res_v1["p"], umbral=umbral_v1)
    m_v2_05 = calcular_metricas(y, res_v2["p"], umbral=UMBRAL_PROBABILIDAD)
    m_v2 = calcular_metricas(y, res_v2["p"], umbral=umbral_v2)
    m_regla = calcular_metricas(y, res_v2["regla"])
    m_mayoria = calcular_metricas(y, res_v2["mayoria"])
    decision = decidir_promocion(m_v1, m_v2, m_regla)

    # Modelo final: todas las filas con objetivo conocido (como TASK-012).
    elegibles = resultado.features.notna().any(axis=1) & etiqueta.notna()
    modelo = _construir_modelo(mejores)
    modelo.fit(resultado.features.loc[elegibles], etiqueta.loc[elegibles])

    features = list(resultado.features.columns)
    fechas = resultado.claves["fecha_semana"]
    metadata = {
        "tarea": "TASK-049",
        "nombre": f"xgboost_automl_dengue_t{horizonte}",
        "version": VERSION_AUTOML,
        "enfermedad": ENFERMEDAD,
        "horizonte_semanas": horizonte,
        "etiqueta": f"casos_dengue_t_mas_{horizonte} > 0",
        "es_definicion_de_brote": False,
        "fecha_entrenamiento": datetime.now(timezone.utc).isoformat(),
        "features": features,
        "n_features": len(features),
        "umbral_probabilidad": umbral_v2,
        "hiperparametros": {**HIPERPARAMETROS, **mejores},
        "datos": {
            "archivo": DATASET_DENGUE.name,
            "filas_panel": int(len(resultado.features)),
            "filas_entrenamiento_final": int(elegibles.sum()),
            "municipios": int(resultado.claves["municipio"].nunique()),
            "primera_semana": fechas.min().date().isoformat(),
            "ultima_semana": fechas.max().date().isoformat(),
        },
        "automl": {
            "motor": f"optuna {_version_optuna()}",
            "sampler": "TPESampler",
            "semilla": SEMILLA,
            "n_trials": n_trials,
            "objetivo": "PR-AUC agrupada en los origenes de busqueda",
            "origenes_busqueda": busq_v2["origenes"],
            "origenes_reserva": res_v2["origenes"],
            "mejor_valor_busqueda": round(float(estudio.best_value), 4),
            "umbral_elegido_en_busqueda": umbral_v2,
            "umbral_v1_elegido_en_busqueda": umbral_v1,
            "trials": [
                {
                    "numero": t.number,
                    "valor": round(float(t.value), 4),
                    "parametros": _limpiar(t.params),
                }
                for t in estudio.trials
            ],
        },
        "validacion_reserva": {
            "protocolo": (
                "walk-forward por fecha; origenes de reserva distintos de "
                "los de busqueda"
            ),
            "n": m_v2["n"],
            "positivos": m_v2["positivos"],
            "v1_umbral_0_5": m_v1,
            "v1_umbral_de_busqueda": m_v1_umbral,
            "v2_umbral_0_5": m_v2_05,
            "v2_umbral_de_busqueda": m_v2,
            "regla_casos_recientes": m_regla,
            "clase_mayoritaria": m_mayoria,
        },
        "decision": decision,
        "promovido": decision["promover"],
        "advertencias": list(ADVERTENCIAS) + list(ADVERTENCIAS_AUTOML),
        "entorno": {
            "python": platform.python_version(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "xgboost": xgboost.__version__,
            "scikit_learn": sklearn.__version__,
            "optuna": _version_optuna(),
        },
    }
    if guardar:
        guardar_artefacto(modelo, metadata, directorio=directorio)
    return metadata


def _version_optuna() -> str:
    import optuna

    return optuna.__version__


def _imprimir_resumen(metadata: dict) -> None:
    h = metadata["horizonte_semanas"]
    a = metadata["automl"]
    v = metadata["validacion_reserva"]
    print(f"\nHorizonte t+{h} | {metadata['etiqueta']}")
    print(
        f"  Busqueda: origenes {a['origenes_busqueda']} | "
        f"PR-AUC={a['mejor_valor_busqueda']} | umbral={a['umbral_elegido_en_busqueda']}"
    )
    print(
        f"  Reserva:  origenes {a['origenes_reserva']} | "
        f"n={v['n']} positivos={v['positivos']}"
    )
    filas = (
        ("v1 (umbral 0.5)", "v1_umbral_0_5"),
        ("v1 (umbral busqueda)", "v1_umbral_de_busqueda"),
        ("v2 (umbral 0.5)", "v2_umbral_0_5"),
        ("v2 (umbral busqueda)", "v2_umbral_de_busqueda"),
        ("regla casos recientes", "regla_casos_recientes"),
        ("clase mayoritaria", "clase_mayoritaria"),
    )
    for nombre, clave in filas:
        m = v[clave]
        print(
            f"  {nombre:<22} acc={m['accuracy']} bal_acc={m['balanced_accuracy']} "
            f"F1={m['f1']} recall={m['recall']} ROC-AUC={m['roc_auc']} "
            f"PR-AUC={m['pr_auc']} Brier={m['brier']}"
        )
    d = metadata["decision"]
    print(f"  Criterios (margen {d['margen']}): {d['criterios']}")
    print(f"  PROMOVER v2: {'SI' if d['promover'] else 'NO'}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="AutoML (Optuna) sobre el baseline de dengue (TASK-049)."
    )
    parser.add_argument(
        "--horizonte", type=int, choices=list(HORIZONTES), default=None
    )
    parser.add_argument("--todos", action="store_true", help="t+3 y t+4.")
    parser.add_argument("--n-trials", type=int, default=N_TRIALS)
    parser.add_argument(
        "--guardar", action="store_true", help="Guarda el artefacto v2."
    )
    args = parser.parse_args(argv)

    if args.todos and args.horizonte is not None:
        parser.error("Usar --todos o --horizonte, no ambos.")
    if not args.todos and args.horizonte is None:
        parser.error("Indicar --todos o --horizonte 3|4.")
    if args.n_trials < 1:
        parser.error("--n-trials debe ser >= 1.")

    resultado = cargar_features()
    for horizonte in HORIZONTES if args.todos else (args.horizonte,):
        metadata = ejecutar_automl(
            resultado,
            horizonte,
            n_trials=args.n_trials,
            guardar=args.guardar,
        )
        _imprimir_resumen(metadata)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
