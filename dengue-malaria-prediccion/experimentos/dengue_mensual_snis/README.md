# Experimento: predicción mensual de brotes de dengue con datos históricos

Experimento aparte. **No modifica el modelo semanal, la API ni la interfaz.**

## Pregunta

Con la serie histórica del SNIS, ¿un XGBoost con AutoML predice si el mes
siguiente habrá brote mejor que una regla simple?

## Protocolo

| | |
|---|---|
| Municipios | Guayaramerín, Ixiamas, Palos Blancos, San Buenaventura |
| Casos | SNIS mensual por municipio, 2005-2021 |
| Clima | NASA POWER mensual (temperatura, humedad, lluvia) |
| Brote | casos > cuartil 3 del mismo mes en los 7 años anteriores, y ≥ 5 casos (canal endémico) |
| Predicción | al cierre del mes *t*, si *t+1* será de brote |
| Desarrollo | 2012-2018 (336 filas, 68 brotes); ajuste con walk-forward por año |
| Prueba | 2019-2021 (144 filas, 42 brotes), no usada para ajustar nada |
| AutoML | Optuna, 60 intentos, semilla 42, objetivo PR-AUC en validación |
| Criterio fijado antes de correr | AutoML funciona si supera a la mejor regla en PR-AUC **y** en F1 por ≥ 0,02 |

## Resultados en 2019-2021

| Modelo | PR-AUC | ROC-AUC | F1 | Precisión | Recall | Brotes detectados | Falsas alarmas |
|---|---:|---:|---:|---:|---:|---:|---:|
| Regla: hubo brote el mes pasado | 0,444 | 0,693 | 0,565 | 0,558 | 0,571 | 24 de 42 | 19 |
| Regla: casos recientes | 0,502 | 0,752 | 0,600 | 0,443 | **0,929** | **39 de 42** | 49 |
| Regla: casos recientes vs. canal | 0,589 | 0,773 | 0,556 | 0,521 | 0,595 | 25 de 42 | 23 |
| **XGBoost sin AutoML** | **0,617** | **0,806** | **0,629** | 0,524 | 0,786 | 33 de 42 | 30 |
| XGBoost con AutoML | 0,565 | 0,801 | 0,596 | 0,500 | 0,738 | 31 de 42 | 31 |

![Precisión y recall](resultados/precision_recall.png)

## Lectura

1. **AutoML no cumple el criterio.** Queda por debajo del XGBoost con
   hiperparámetros fijos: ajustar sobre 2015-2018 no se trasladó a 2019-2021.
2. **El XGBoost sin AutoML tiene los mejores PR-AUC, ROC-AUC y F1**, por unos
   0,03 sobre la mejor regla en cada métrica.
3. **Esa ventaja no es estadísticamente concluyente.** Intervalos del 95 %
   (bootstrap por mes) de XGBoost sin AutoML menos la mejor regla:
   PR-AUC [-0,08; +0,135], F1 [-0,07; +0,12]. Ambos incluyen el cero.
4. **Sensibilidad.** Contando 2019 con los dos sistemas de registro
   (`--ambos-2019`, 47 brotes), el orden entre XGBoost sin y con AutoML se
   mantiene (PR-AUC 0,661 y 0,617) y AutoML tampoco cumple el criterio.

## Qué usa el modelo

![SHAP](resultados/shap.png)

SHAP sobre el modelo con AutoML. Pesan los casos recientes frente a lo normal,
los casos de hace 3 meses, el nivel habitual del mes objetivo y la lluvia del
mes anterior. Son asociaciones que usa el modelo, no evidencia de causalidad.

## Limitaciones

- Datos recopilados por terceros desde el portal del Ministerio
  ([fuente](https://github.com/mauforonda/vigilancia-epidemiologica), sin
  licencia visible), **no cruzados con un reporte oficial**.
- Varios años provienen de la categoría "sospecha diagnóstica": no son
  necesariamente casos confirmados. La clasificación cambia entre años.
- La definición de brote es propia de este experimento; no son brotes
  declarados por la autoridad.
- Supone que los casos del mes *t* se conocen al cerrar el mes. Con retraso de
  reporte, el desempeño real sería menor.
- El clima es reanálisis en un punto por municipio.
- 4 municipios, serie hasta 2021. No valida NFR-001 ni el desempeño en 2026.

## Reproducir

Desde esta carpeta, con el `.venv` del proyecto:

```powershell
$py = "..\..\..\.venv\Scripts\python.exe"
& $py preparar_datos.py             # opcional: datos/panel_mensual.csv ya está
& $py verificar.py -v               # 4 pruebas contra fuga de información
& $py experimento.py                # ~2-3 min
& $py experimento.py --ambos-2019   # sensibilidad
```

## Para descartarlo

Todo vive en `dengue-malaria-prediccion/experimentos/`. Borrar esa carpeta lo
elimina por completo.
