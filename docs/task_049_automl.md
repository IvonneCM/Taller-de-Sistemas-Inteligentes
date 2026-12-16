# TASK-049: AutoML (Optuna) sobre el baseline XGBoost de dengue

Implementación: `dengue-malaria-prediccion/app/ml/automl.py`.
Pruebas: `dengue-malaria-prediccion/tests/ml/test_automl.py` (18 pruebas).
Artefactos: `app/ml/artifacts/baseline_dengue_t{3,4}_v2*.json` (con la
metadata completa: trials, orígenes, métricas y decisión).

## Qué hace

Busca los hiperparámetros de XGBoost y el umbral de decisión de cada horizonte
(t+3 y t+4) con **Optuna** (TPE, semilla 42, 40 trials), sin romper el
protocolo de TASK-012:

- Sigue siendo **walk-forward por fecha** (`particiones_walk_forward`).
- Los orígenes se dividen en dos grupos **disjuntos y cronológicos**:
  *búsqueda* (Optuna elige hiperparámetros y umbral) y *reserva* (solo se
  evalúa, una vez). **Todo lo que se reporta y la decisión salen de la
  reserva**; optimizar y reportar sobre los mismos orígenes sería sobreajuste
  (experimento C de `resultados_experimentales.md`).
- Objetivo de la búsqueda: PR-AUC agrupada en los orígenes de búsqueda
  (independiente del umbral).
- Espacio chico y regularizado: `max_depth` 1-4, `n_estimators` 50-300,
  `learning_rate` 0,01-0,2, `reg_lambda`, `reg_alpha`, `gamma`,
  `min_child_weight`, `subsample`, `colsample_bytree`.
- El ganador sigue siendo un **XGBoost guardado como `Booster` JSON** (v2), por
  lo que `cargar_artefacto`, `predecir_probabilidad` y SHAP lo leen sin
  cambios.

| Horizonte | Orígenes de búsqueda | Orígenes de reserva |
|---|---|---|
| t+3 | 2026-02-09, 02-16 | 2026-02-23, 03-02 (56 predicciones, 13 positivos) |
| t+4 | 2026-02-16 | 2026-02-23 (28 predicciones, **1 positivo**) |

## Criterio para quedarse con v2

`decidir_promocion` exige **todo** lo siguiente en la reserva, con margen de
0,02: reserva con al menos 10 positivos; ROC-AUC y PR-AUC de v2 superiores a
v1; y balanced accuracy de v2 (con el umbral elegido en búsqueda) superior a la
de la regla simple de casos recientes. Una métrica indefinida no cuenta.

El mínimo de positivos se añadió al ver que en t+4 la reserva tiene **un solo
positivo**: sin esa condición el criterio habría "promovido" v2 por un
ROC-AUC de 0,96 que depende de un único caso.

## Resultados (reserva)

### t+3 (56 predicciones, 13 positivos)

| Modelo | Accuracy | Bal. acc. | F1 | Recall | ROC-AUC | PR-AUC | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|
| v1, umbral 0,5 | 0,6071 | 0,5295 | 0,3125 | 0,3846 | 0,5850 | **0,4259** | **0,2617** |
| v1, umbral de búsqueda (0,80) | 0,7321 | 0,5841 | 0,3478 | 0,3077 | 0,5850 | 0,4259 | 0,2617 |
| v2, umbral 0,5 = de búsqueda | 0,6250 | 0,5948 | 0,4000 | 0,5385 | 0,5886 | 0,3288 | 0,2660 |
| Regla casos recientes | 0,5536 | **0,6020** | **0,4186** | **0,6923** | **0,6020** | 0,2791 | 0,4464 |
| Clase mayoritaria | 0,7679 | 0,5000 | 0,0 | 0,0 | — | 0,2170 | 0,2134 |

**Decisión: no se promueve v2.** Su ROC-AUC mejora 0,004 (menos que el margen),
su PR-AUC **empeora** y no supera a la regla simple en balanced accuracy.

### t+4 (28 predicciones, 1 positivo)

v2 sale mejor que v1 y que la regla (ROC-AUC 0,963 contra 0,889 y 0,722), pero
con un solo positivo la cifra depende de un único caso. **No concluyente; no se
promueve.** Con solo 2 orígenes en t+4 no hay forma honesta de separar búsqueda
y reserva con más datos.

### Hiperparámetros elegidos

| | t+3 | t+4 |
|---|---:|---:|
| `max_depth` | 1 | 1 |
| `n_estimators` | 250 | 250 |
| `learning_rate` | 0,0981 | 0,0237 |
| `min_child_weight` | 1 | 3 |
| `reg_lambda` | 2,43 | 1,43 |

La búsqueda converge a **árboles de profundidad 1** (tocones): con tan pocos
datos el modelo más simple posible es el que mejor generaliza dentro de la
búsqueda. Es una señal más de que el cuello de botella son los datos y no los
hiperparámetros.

## Sobre el umbral de decisión

- Elegir el umbral en búsqueda es **metodológicamente correcto** (no usa la
  reserva) y se mantiene en el código y la metadata.
- **No mejora de forma fiable:** el umbral de v1 cambia de 0,5 a 0,8 y sube la
  balanced accuracy de 0,53 a 0,58 en la reserva, pero con 13 positivos esa
  diferencia es ruido; en t+4 el mismo método elige 0,85 para v1 y la
  balanced accuracy baja de 0,94 a 0,50 (recall 0).
- **El sistema no lo usa:** `prediccion.py` no lee `umbral_probabilidad` del
  modelo. Los niveles de riesgo salen de bandas fijas (33,33 % y 66,67 %) y las
  alertas del umbral de la tabla `umbrales_configuracion` (70 % por defecto).
  Lo que sí afecta a la operación es que la **probabilidad esté calibrada**.

## Compatibilidad con SHAP

Se verificó con v2 reales: `explicar_observacion` devuelve las 24 variables y
`valor_base + suma(pesos) = salida_modelo` con error ≤ 2·10⁻⁶ (tolerancia
1·10⁻⁵). `explicabilidad.py` y `prediccion.py` cargan `MODEL_VERSION`
(`v1`); activar v2 requeriría cambiar esa constante y **regenerar la
evidencia SHAP** (`docs/evidencias/`), que corresponde a v1.

## Estado y limitaciones

- v2 **no reemplaza** a v1: `entrenamiento.MODEL_VERSION` sigue en `"v1"`. Los
  artefactos v2 se conservan como evidencia del intento.
- Reserva de 56 y 28 predicciones (13 y 1 positivos): cualquier diferencia
  pequeña es ruido. Estas métricas son **exploratorias** y no validan NFR-001
  ni NFR-002.
- Los límites de fondo siguen siendo los de TASK-012: 13 semanas de 2026, la
  etiqueta "al menos un caso" no es un brote, clima modelado (NASA POWER) y
  regla de disponibilidad hipotética.
- Para mejorar de verdad hace falta más historia y otros años, no más búsqueda.

## Reproducción

Desde `dengue-malaria-prediccion/` (requiere `optuna`, ya en
`requirements-ml.txt`):

```powershell
python -m app.ml.automl --todos            # solo muestra resultados
python -m app.ml.automl --todos --guardar  # guarda baseline_dengue_t*_v2*
python -m pytest tests/ml/test_automl.py -q
```

La corrida es determinista (semilla 42, `n_jobs=1`) y tarda ~25 s.
